"""Feasibility probe: can the 78 unplanned nets be routed at all?

Two scenarios:
  A) pad-only board (no applied copper) -> geometric ceiling
  B) full board (138 applied nets as obstacles) -> current reality
Uses exact A* blocking semantics but with a *DRC-exact* pad margin (clearance 5.98 + half track 5)
instead of the router's conservative 13 mil mask.
"""
import json, sys, time, math
from collections import deque
import numpy as np
from scipy import ndimage

BOARD = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
STEP = 5.0
TRACK_W = 10.0
CLR = 5.98
PAD_MARGIN = CLR + TRACK_W / 2.0          # 10.98 mil from pad copper edge
VIA_D = 24.02
VIA_R = VIA_D / 2.0
VIA_PAD_MARGIN = CLR + VIA_R              # 17.99
TRACK_CLEAR = TRACK_W + CLR               # 15.98
VIA_TRACK_CLEAR = VIA_R + TRACK_W / 2.0 + CLR   # 22.99
VIA_VIA_CLEAR = VIA_D + CLR               # 30.0
EDGE_TRACK = 15.0

def mmnorm(v):
    return v * 1000.0 / 25.4 if abs(v) < 10 else v

dump = json.load(open(BOARD, encoding='utf-8'))
brief = json.load(open('tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json', encoding='utf-8'))
targets = brief['needs_unplanned']
ob = dump['outline']['bbox']
xmin, ymin, xmax, ymax = ob['minX'], ob['minY'], ob['maxX'], ob['maxY']
nx = int(math.floor((xmax - xmin) / STEP)) + 1
ny = int(math.floor((ymax - ymin) / STEP)) + 1
NL = 6
print('grid %dx%d' % (nx, ny), flush=True)

class Pad:
    __slots__ = ('des', 'pin', 'net', 'x', 'y', 'kind', 'w', 'h', 'rot', 'layers', 'ix', 'iy')

def snap(x, y):
    return (max(0, min(nx - 1, int(round((x - xmin) / STEP)))),
            max(0, min(ny - 1, int(round((y - ymin) / STEP)))))

def pad_cells(p, margin):
    R = max(p.w, p.h) / 2.0 + margin + 2 * STEP
    ix0 = max(0, int(math.floor((p.x - R - xmin) / STEP)))
    ix1 = min(nx - 1, int(math.ceil((p.x + R - xmin) / STEP)))
    iy0 = max(0, int(math.floor((p.y - R - ymin) / STEP)))
    iy1 = min(ny - 1, int(math.ceil((p.y + R - ymin) / STEP)))
    if ix1 < ix0 or iy1 < iy0:
        return None
    xs = xmin + np.arange(ix0, ix1 + 1) * STEP
    ys = ymin + np.arange(iy0, iy1 + 1) * STEP
    X, Y = np.meshgrid(xs, ys)
    dx, dy = X - p.x, Y - p.y
    if p.rot:
        a = math.radians(-p.rot); c, s = math.cos(a), math.sin(a)
        lx, ly = dx * c - dy * s, dx * s + dy * c
    else:
        lx, ly = dx, dy
    if p.kind == 'RECT':
        qx = np.abs(lx) - p.w / 2.0; qy = np.abs(ly) - p.h / 2.0
        D = np.where((qx <= 0) & (qy <= 0), np.maximum(qx, qy),
                     np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)))
    elif p.kind == 'OVAL':
        if p.w >= p.h:
            a2 = (p.w - p.h) / 2.0; t = np.clip(lx, -a2, a2)
            D = np.hypot(lx - t, ly) - p.h / 2.0
        else:
            a2 = (p.h - p.w) / 2.0; t = np.clip(ly, -a2, a2)
            D = np.hypot(lx, ly - t) - p.w / 2.0
    elif abs(p.w - p.h) < 1e-6:
        D = np.hypot(lx, ly) - p.w / 2.0
    else:
        D = np.hypot(lx, ly) - max(p.w, p.h) / 2.0
    return ix0, ix1, iy0, iy1, D

pads = []
for c in dump['components']:
    for p in c.get('pads', []):
        sh = p.get('shape') or []
        if len(sh) < 3:
            continue
        w, h = mmnorm(sh[1]), mmnorm(sh[2])
        pl = p.get('layer')
        if pl == 12 or p.get('hole'):
            layers = list(range(NL))
        elif pl in (1, 2, 15, 16, 17, 18):
            layers = [([1, 2, 15, 16, 17, 18].index(pl))]
        else:
            layers = list(range(NL))
        q = Pad()
        q.des, q.pin, q.net = c['designator'], p.get('padNumber'), (p.get('net') or '').strip()
        q.x, q.y, q.kind, q.w, q.h, q.rot, q.layers = p['x'], p['y'], sh[0], w, h, p.get('rotation') or 0, layers
        q.ix, q.iy = snap(q.x, q.y)
        pads.append(q)
print('pads parsed', len(pads), flush=True)

padT = np.zeros((NL, ny, nx), np.uint16)
padV = np.zeros((NL, ny, nx), np.uint16)
for q in pads:
    for l in q.layers:
        c = pad_cells(q, PAD_MARGIN)
        if c:
            ix0, ix1, iy0, iy1, D = c
            padT[l, iy0:iy1+1, ix0:ix1+1] += (D < PAD_MARGIN).astype(np.uint16)
        c = pad_cells(q, VIA_PAD_MARGIN)
        if c:
            ix0, ix1, iy0, iy1, D = c
            padV[l, iy0:iy1+1, ix0:ix1+1] += (D < VIA_PAD_MARGIN).astype(np.uint16)

# occ from applied copper (scenario B)
occT = np.zeros((NL, ny, nx), np.int16)
copper = dump.get('copper') or {}
LAYERIDX = {1: 0, 2: 1, 15: 2, 16: 3, 17: 4, 18: 5}
netset = {}
for ln in copper.get('lines') or []:
    n = (ln.get('net') or '').strip()
    if not n or ln.get('layer') not in LAYERIDX:
        continue
    netset[n] = netset.get(n, 0) + 1
    l = LAYERIDX[ln['layer']]
    x1, y1, x2, y2 = ln['startX'], ln['startY'], ln['endX'], ln['endY']
    r = TRACK_CLEAR
    ix0 = max(0, int(math.floor((min(x1, x2) - r - xmin) / STEP)))
    ix1 = min(nx - 1, int(math.ceil((max(x1, x2) + r - xmin) / STEP)))
    iy0 = max(0, int(math.floor((min(y1, y2) - r - ymin) / STEP)))
    iy1 = min(ny - 1, int(math.ceil((max(y1, y2) + r - ymin) / STEP)))
    if ix1 < ix0 or iy1 < iy0:
        continue
    xs = xmin + np.arange(ix0, ix1 + 1) * STEP
    ys = ymin + np.arange(iy0, iy1 + 1) * STEP
    X, Y = np.meshgrid(xs, ys)
    dx, dy = x2 - x1, y2 - y1
    l2 = dx*dx + dy*dy
    if l2 <= 1e-9:
        Dd = np.hypot(X - x1, Y - y1)
    else:
        t = np.clip(((X - x1)*dx + (Y - y1)*dy) / l2, 0, 1)
        Dd = np.hypot(X - (x1 + t*dx), Y - (y1 + t*dy))
    occT[l, iy0:iy1+1, ix0:ix1+1][Dd < r] = 1
print('copper obstacle cells/layer:', [int(occT[l].sum()) for l in range(NL)], flush=True)

ix_lo = int(math.ceil(EDGE_TRACK / STEP)); ix_hi = nx - 1 - ix_lo
iy_lo = int(math.ceil(EDGE_TRACK / STEP)); iy_hi = ny - 1 - iy_lo
edge_ok = np.zeros((ny, nx), bool); edge_ok[iy_lo:iy_hi+1, ix_lo:ix_hi+1] = True

by_net = {}
for q in pads:
    if q.net:
        by_net.setdefault(q.net, []).append(q)

def own_arrays(net):
    ownT = np.zeros((NL, ny, nx), bool)
    ownV = np.zeros((NL, ny, nx), bool)
    for q in by_net.get(net, []):
        for l in q.layers:
            c = pad_cells(q, PAD_MARGIN)
            if c:
                ix0, ix1, iy0, iy1, D = c
                ownT[l, iy0:iy1+1, ix0:ix1+1] |= (D < PAD_MARGIN)
            c = pad_cells(q, VIA_PAD_MARGIN)
            if c:
                ix0, ix1, iy0, iy1, D = c
                ownV[l, iy0:iy1+1, ix0:ix1+1] |= (D < VIA_PAD_MARGIN)
    return ownT, ownV

def reachable(net, with_copper):
    ownT, ownV = own_arrays(net)
    free = np.zeros((NL, ny, nx), bool)
    for l in range(NL):
        ok = (padT[l] == 0) | ownT[l]
        if with_copper:
            ok &= ~(occT[l] != 0)
        free[l] = ok & edge_ok
    via_ok = np.zeros((ny, nx), bool)
    for l in range(NL):
        v = (padV[l] == 0) | ownV[l]
        if with_copper:
            v &= ~(occT[l].astype(bool))   # conservative: via also needs track-free on all layers
        via_ok &= v
    via_ok &= edge_ok
    labels, offsets, tot = [], [], 0
    for l in range(NL):
        lab, n = ndimage.label(free[l], structure=np.ones((3, 3), int))
        labels.append(lab); offsets.append(tot); tot += n + 1
    parent = list(range(tot))
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]; a = parent[a]
        return a
    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb: parent[rb] = ra
    ys, xs = np.nonzero(via_ok)
    for y, x in zip(ys, xs):
        base = None
        for l in range(NL):
            lb = labels[l][y, x]
            if lb:
                k = offsets[l] + lb
                if base is None: base = k
                else: union(base, k)
    roots = []
    for q in by_net.get(net, []):
        s = set()
        for l in q.layers:
            c = pad_cells(q, PAD_MARGIN)
            if not c: continue
            ix0, ix1, iy0, iy1, D = c
            ys2, xs2 = np.nonzero(D < PAD_MARGIN)
            for yy, xx in zip(ys2, xs2):
                X, Y = ix0+xx, iy0+yy
                if not edge_ok[Y, X]: continue
                for dx in (-1, 0, 1):
                    for dy in (-1, 0, 1):
                        a, b = X+dx, Y+dy
                        if 0 <= a < nx and 0 <= b < ny and free[l][b, a]:
                            lb = labels[l][b, a]
                            if lb: s.add(find(offsets[l] + lb))
        roots.append(s)
    common = set.intersection(*roots) if roots else set()
    return len(common) > 0, common, roots

for scenario, wc in (('PAD_ONLY', False), ('WITH_COPPER', True)):
    t0 = time.time()
    okc = 0
    bad = []
    for net in targets:
        good, common, roots = reachable(net, wc)
        if good: okc += 1
        else: bad.append(net)
    print('\n=== %s: reachable %d / %d   (%.1fs)' % (scenario, okc, len(targets), time.time()-t0), flush=True)
    print('    unreachable:', ','.join(bad), flush=True)
