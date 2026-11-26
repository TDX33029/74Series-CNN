"""Exact-DRC-margin connectivity at 2.5 mil. Decides whether the 78 nets are
routable without touching applied copper.

Margins (from live rules): clearance 5.98, track 10 wide, track-track 4.02,
via dia 24.02. A track centerline must stay:
  - >= 10.98 mil from any other net's pad copper
  - >= 14.02 mil from any other net's track centerline
  - >= 21.03 mil from any other net's via centre
Vias must stay >= 17.99 from pad copper, 21.03 from track, 30.0 from via.
"""
import json, sys, time, math
import numpy as np
from scipy import ndimage

BOARD = sys.argv[1] if len(sys.argv) > 1 else 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
STEP = float(sys.argv[2]) if len(sys.argv) > 2 else 2.5
LAYERS = [1, 2, 15, 16, 17, 18]
NL = len(LAYERS)
CLR = 5.98
TRK = 10.0
CLR_TT = 4.02
VIA_D = 24.02
PAD_M = CLR + TRK / 2.0                 # 10.98
TRK_M = TRK / 2.0 + CLR_TT + TRK / 2.0  # 14.02
VIA_M = VIA_D / 2.0 + CLR + TRK / 2.0   # 21.01
VIA_PAD_M = CLR + VIA_D / 2.0           # 17.99
VIA_VIA_M = VIA_D + CLR                 # 30.0
EDGE = 15.0

def mmnorm(v):
    return v * 1000.0 / 25.4 if abs(v) < 10 else v

dump = json.load(open(BOARD, encoding='utf-8'))
brief = json.load(open('tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json', encoding='utf-8'))
targets = brief['needs_unplanned']
ob = dump['outline']['bbox']
xmin, ymin, xmax, ymax = ob['minX'], ob['minY'], ob['maxX'], ob['maxY']
nx = int(math.floor((xmax - xmin) / STEP)) + 1
ny = int(math.floor((ymax - ymin) / STEP)) + 1
print('grid %dx%d step %.2f  (%.1f MB/layer)' % (nx, ny, STEP, nx * ny / 1e6), flush=True)

def snap(x, y):
    return (max(0, min(nx - 1, int(round((x - xmin) / STEP)))),
            max(0, min(ny - 1, int(round((y - ymin) / STEP)))))

class Pad:
    __slots__ = ('des', 'pin', 'net', 'x', 'y', 'kind', 'w', 'h', 'rot', 'layers', 'ix', 'iy')

def pad_dist_field(p, margin):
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
            lays = list(range(NL))
        elif pl in LAYERS:
            lays = [LAYERS.index(pl)]
        else:
            lays = list(range(NL))
        q = Pad()
        q.des, q.pin, q.net = c['designator'], p.get('padNumber'), (p.get('net') or '').strip()
        q.x, q.y, q.kind, q.w, q.h, q.rot, q.layers = p['x'], p['y'], sh[0], w, h, p.get('rotation') or 0, lays
        q.ix, q.iy = snap(q.x, q.y)
        pads.append(q)
print('pads', len(pads), flush=True)

# ---- masks
padT = np.zeros((NL, ny, nx), np.uint8)
padV = np.zeros((NL, ny, nx), np.uint8)
for q in pads:
    for l in q.layers:
        c = pad_dist_field(q, PAD_M)
        if c:
            ix0, ix1, iy0, iy1, D = c
            padT[l, iy0:iy1+1, ix0:ix1+1] |= (D < PAD_M).astype(np.uint8)
        c = pad_dist_field(q, VIA_PAD_M)
        if c:
            ix0, ix1, iy0, iy1, D = c
            padV[l, iy0:iy1+1, ix0:ix1+1] |= (D < VIA_PAD_M).astype(np.uint8)
print('pad masks done', flush=True)

occT = np.zeros((NL, ny, nx), np.uint8)
occV = np.zeros((NL, ny, nx), np.uint8)
copper = dump.get('copper') or {}
LIDX = {l: i for i, l in enumerate(LAYERS)}

def stamp(arr, x1, y1, x2, y2, radius, value=1):
    ix0 = max(0, int(math.floor((min(x1, x2) - radius - xmin) / STEP)))
    ix1 = min(nx - 1, int(math.ceil((max(x1, x2) + radius - xmin) / STEP)))
    iy0 = max(0, int(math.floor((min(y1, y2) - radius - ymin) / STEP)))
    iy1 = min(ny - 1, int(math.ceil((max(y1, y2) + radius - ymin) / STEP)))
    if ix1 < ix0 or iy1 < iy0:
        return
    xs = xmin + np.arange(ix0, ix1 + 1) * STEP
    ys = ymin + np.arange(iy0, iy1 + 1) * STEP
    X, Y = np.meshgrid(xs, ys)
    dx, dy = x2 - x1, y2 - y1
    l2 = dx*dx + dy*dy
    if l2 <= 1e-9:
        D = np.hypot(X - x1, Y - y1)
    else:
        t = np.clip(((X - x1)*dx + (Y - y1)*dy) / l2, 0, 1)
        D = np.hypot(X - (x1 + t*dx), Y - (y1 + t*dy))
    arr[iy0:iy1+1, ix0:ix1+1][D < radius] = value

t0 = time.time()
for ln in copper.get('lines') or []:
    l = LIDX.get(ln.get('layer'))
    if l is None:
        continue
    stamp(occT[l], ln['startX'], ln['startY'], ln['endX'], ln['endY'], TRK_M)
    stamp(occV[l], ln['startX'], ln['startY'], ln['endX'], ln['endY'], VIA_M)
print('track stamps %.1fs' % (time.time()-t0), flush=True)
t0 = time.time()
for v in copper.get('vias') or []:
    for l in range(NL):
        rr = int(math.ceil((VIA_M + 3) / STEP))
        ix, iy = snap(v['x'], v['y'])
        ix0, ix1 = max(0, ix-rr), min(nx-1, ix+rr)
        iy0, iy1 = max(0, iy-rr), min(ny-1, iy+rr)
        xs = xmin + np.arange(ix0, ix1+1) * STEP
        ys = ymin + np.arange(iy0, iy1+1) * STEP
        X, Y = np.meshgrid(xs, ys)
        D = np.hypot(X - v['x'], Y - v['y'])
        occT[l, iy0:iy1+1, ix0:ix1+1][D < VIA_M] = 1
        occV[l, iy0:iy1+1, ix0:ix1+1][D < VIA_VIA_M] = 1
print('via stamps %.1fs' % (time.time()-t0), flush=True)

ix_lo = int(math.ceil(EDGE / STEP)); ix_hi = nx - 1 - ix_lo
iy_lo = int(math.ceil(EDGE / STEP)); iy_hi = ny - 1 - iy_lo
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
            c = pad_dist_field(q, PAD_M)
            if c:
                ix0, ix1, iy0, iy1, D = c
                ownT[l, iy0:iy1+1, ix0:ix1+1] |= (D < PAD_M)
            c = pad_dist_field(q, VIA_PAD_M)
            if c:
                ix0, ix1, iy0, iy1, D = c
                ownV[l, iy0:iy1+1, ix0:ix1+1] |= (D < VIA_PAD_M)
    return ownT, ownV

def analyse(net, with_copper=True):
    ownT, ownV = own_arrays(net)
    free = np.zeros((NL, ny, nx), bool)
    for l in range(NL):
        ok = (padT[l] == 0) | ownT[l]
        if with_copper:
            ok &= (occT[l] == 0)
        free[l] = ok & edge_ok
    via_ok = np.ones((ny, nx), bool)
    for l in range(NL):
        v = (padV[l] == 0) | ownV[l]
        if with_copper:
            v &= (occV[l] == 0)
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
            c = pad_dist_field(q, PAD_M)
            if not c: continue
            ix0, ix1, iy0, iy1, D = c
            ys2, xs2 = np.nonzero(D < PAD_M)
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
    return len(common) > 0, roots

nets = sys.argv[3].split(',') if len(sys.argv) > 3 else targets
okc, bad = 0, []
t0 = time.time()
for net in nets:
    good, roots = analyse(net)
    if good:
        okc += 1
    else:
        bad.append(net)
        print('  SEALED', net, [len(r) for r in roots], flush=True)
print('\n=== EXACT-MARGIN @%.2fmil: connected %d / %d (%.1fs)' % (STEP, okc, len(nets), time.time()-t0))
print('sealed:', ','.join(bad))
