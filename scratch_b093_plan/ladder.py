"""Connectivity vs margin/step ladder.

Sweeps pad/track/via safety margins and reports how many of the 78 target nets
still have all pads in one connected free component.
"""
import json, sys, time, math
import numpy as np
from scipy import ndimage

BOARD = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
LAYERS = [1, 2, 15, 16, 17, 18]
NL = len(LAYERS)
CLR = 5.98
TRK = 10.0
CLR_TT = 4.02
VIA_D = 24.02
EDGE = 15.0

def mmnorm(v):
    return v * 1000.0 / 25.4 if abs(v) < 10 else v

dump = json.load(open(BOARD, encoding='utf-8'))
brief = json.load(open('tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json', encoding='utf-8'))
targets = brief['needs_unplanned']
ob = dump['outline']['bbox']
xmin, ymin, xmax, ymax = ob['minX'], ob['minY'], ob['maxX'], ob['maxY']

class Pad:
    __slots__ = ('des', 'pin', 'net', 'x', 'y', 'kind', 'w', 'h', 'rot', 'layers', 'ix', 'iy')

_pads_cache = None
def load_pads():
    global _pads_cache
    if _pads_cache is not None:
        return _pads_cache
    out = []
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
            out.append(q)
    _pads_cache = out
    return out

def run(step, pad_m, trk_m, via_m, via_pad_m, via_via_m, nets):
    nx = int(math.floor((xmax - xmin) / step)) + 1
    ny = int(math.floor((ymax - ymin) / step)) + 1
    pads = load_pads()
    def snap(x, y):
        return (max(0, min(nx - 1, int(round((x - xmin) / step)))),
                max(0, min(ny - 1, int(round((y - ymin) / step)))))
    def dist_field(p, margin):
        R = max(p.w, p.h) / 2.0 + margin + 2 * step
        ix0 = max(0, int(math.floor((p.x - R - xmin) / step)))
        ix1 = min(nx - 1, int(math.ceil((p.x + R - xmin) / step)))
        iy0 = max(0, int(math.floor((p.y - R - ymin) / step)))
        iy1 = min(ny - 1, int(math.ceil((p.y + R - ymin) / step)))
        if ix1 < ix0 or iy1 < iy0:
            return None
        xs = xmin + np.arange(ix0, ix1 + 1) * step
        ys = ymin + np.arange(iy0, iy1 + 1) * step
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

    padT = np.zeros((NL, ny, nx), np.uint8)
    padV = np.zeros((NL, ny, nx), np.uint8)
    own = {}
    for q in pads:
        for l in q.layers:
            c = dist_field(q, pad_m)
            if c:
                ix0, ix1, iy0, iy1, D = c
                m = (D < pad_m)
                padT[l, iy0:iy1+1, ix0:ix1+1] |= m.astype(np.uint8)
                if q.net:
                    o = own.setdefault(q.net, np.zeros((NL, ny, nx), bool))
                    o[l, iy0:iy1+1, ix0:ix1+1] |= m
            c = dist_field(q, via_pad_m)
            if c:
                ix0, ix1, iy0, iy1, D = c
                padV[l, iy0:iy1+1, ix0:ix1+1] |= (D < via_pad_m).astype(np.uint8)

    occT = np.zeros((NL, ny, nx), np.uint8)
    occV = np.zeros((NL, ny, nx), np.uint8)
    LIDX = {l: i for i, l in enumerate(LAYERS)}
    def stamp(arr, x1, y1, x2, y2, radius):
        ix0 = max(0, int(math.floor((min(x1, x2) - radius - xmin) / step)))
        ix1 = min(nx - 1, int(math.ceil((max(x1, x2) + radius - xmin) / step)))
        iy0 = max(0, int(math.floor((min(y1, y2) - radius - ymin) / step)))
        iy1 = min(ny - 1, int(math.ceil((max(y1, y2) + radius - ymin) / step)))
        if ix1 < ix0 or iy1 < iy0:
            return
        xs = xmin + np.arange(ix0, ix1 + 1) * step
        ys = ymin + np.arange(iy0, iy1 + 1) * step
        X, Y = np.meshgrid(xs, ys)
        dx, dy = x2 - x1, y2 - y1
        l2 = dx*dx + dy*dy
        if l2 <= 1e-9:
            D = np.hypot(X - x1, Y - y1)
        else:
            t = np.clip(((X - x1)*dx + (Y - y1)*dy) / l2, 0, 1)
            D = np.hypot(X - (x1 + t*dx), Y - (y1 + t*dy))
        arr[iy0:iy1+1, ix0:ix1+1][D < radius] = 1

    for ln in (dump.get('copper') or {}).get('lines') or []:
        l = LIDX.get(ln.get('layer'))
        if l is None:
            continue
        stamp(occT[l], ln['startX'], ln['startY'], ln['endX'], ln['endY'], trk_m)
        stamp(occV[l], ln['startX'], ln['startY'], ln['endX'], ln['endY'], via_m)
    for v in (dump.get('copper') or {}).get('vias') or []:
        ix, iy = snap(v['x'], v['y'])
        rr = int(math.ceil((via_m + 3) / step))
        for l in range(NL):
            ix0, ix1 = max(0, ix-rr), min(nx-1, ix+rr)
            iy0, iy1 = max(0, iy-rr), min(ny-1, iy+rr)
            xs = xmin + np.arange(ix0, ix1+1) * step
            ys = ymin + np.arange(iy0, iy1+1) * step
            X, Y = np.meshgrid(xs, ys)
            D = np.hypot(X - v['x'], Y - v['y'])
            occT[l, iy0:iy1+1, ix0:ix1+1][D < via_m] = 1
            occV[l, iy0:iy1+1, ix0:ix1+1][D < via_via_m] = 1

    ix_lo = int(math.ceil(EDGE / step)); ix_hi = nx - 1 - ix_lo
    iy_lo = int(math.ceil(EDGE / step)); iy_hi = ny - 1 - iy_lo
    edge_ok = np.zeros((ny, nx), bool); edge_ok[iy_lo:iy_hi+1, ix_lo:ix_hi+1] = True

    by_net = {}
    for q in pads:
        if q.net:
            by_net.setdefault(q.net, []).append(q)

    okc, bad = 0, []
    t0 = time.time()
    for net in nets:
        free = np.zeros((NL, ny, nx), bool)
        ownn = own.get(net, np.zeros((NL, ny, nx), bool))
        for l in range(NL):
            free[l] = ((padT[l] == 0) | ownn[l]) & (occT[l] == 0) & edge_ok
        via_ok = np.ones((ny, nx), bool)
        for l in range(NL):
            via_ok &= ((padV[l] == 0) | ownn[l]) & (occV[l] == 0)
        via_ok &= edge_ok
        labels, offs, tot = [], [], 0
        for l in range(NL):
            lab, n = ndimage.label(free[l], structure=np.ones((3, 3), int))
            labels.append(lab); offs.append(tot); tot += n + 1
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
                    k = offs[l] + lb
                    if base is None: base = k
                    else: union(base, k)
        roots = []
        for q in by_net.get(net, []):
            s = set()
            for l in q.layers:
                c = dist_field(q, pad_m)
                if not c: continue
                ix0, ix1, iy0, iy1, D = c
                ys2, xs2 = np.nonzero(D < pad_m)
                for yy, xx in zip(ys2, xs2):
                    X, Y = ix0+xx, iy0+yy
                    if not edge_ok[Y, X]: continue
                    for dx in (-1, 0, 1):
                        for dy in (-1, 0, 1):
                            a, b = X+dx, Y+dy
                            if 0 <= a < nx and 0 <= b < ny and free[l][b, a]:
                                lb = labels[l][b, a]
                                if lb: s.add(find(offs[l] + lb))
            roots.append(s)
        common = set.intersection(*roots) if roots else set()
        if common: okc += 1
        else: bad.append(net)
    print('step=%.2f pad_m=%.2f trk_m=%.2f via_m=%.2f -> %d/%d connected (%.1fs)%s' % (
        step, pad_m, trk_m, via_m, okc, len(nets), time.time()-t0,
        ('' if not bad else '  SEALED=%d' % len(bad))), flush=True)
    return okc, bad

for (step, pm, tm, vm) in [
    (5.0, 11.2, 16.0, 23.0),
    (5.0, 12.0, 16.0, 23.0),
    (5.0, 12.8, 16.0, 23.0),
    (2.5, 11.2, 16.0, 23.0),
]:
    okc, bad = run(step, pm, tm, vm, 19.0, 31.0, targets)
    if bad:
        print('   sealed:', ','.join(bad[:20]), flush=True)
