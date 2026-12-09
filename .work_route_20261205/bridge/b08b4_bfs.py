#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B08b4 六孤立小孔多层BFS桥（到各网主填充）。快速预筛 + exact_clr全量复验(滑条修正)。
"""
import json, math, os, sys, time
from collections import deque
ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT); sys.path.insert(0, os.path.join(ROOT, 'work'))
import exact_clr as X, fills as FIL

SNAP = '.work_route_20261205/bridge/B08A_FC1_b4_snap_now.json'
BOX = (1500.0, 200.0, 2600.0, 1600.0)
STEP = 10.0
LAYERS = (1, 2, 15, 16, 17, 18)
nx = int((BOX[2] - BOX[0]) / STEP) + 1
ny = int((BOX[3] - BOX[1]) / STEP) + 1

snap = json.load(open(SNAP, encoding='utf-8'))
nfix = 0
for c in snap['components']:
    for p in c.get('pads') or []:
        sh = p.get('shape') or []
        if len(sh) >= 3 and isinstance(sh[1], (int, float)) and isinstance(sh[2], (int, float)):
            if min(sh[1], sh[2]) < 5 and max(sh[1], sh[2]) >= 20:
                t0 = str(sh[0]).upper()
                if t0.startswith('OVAL'):
                    p['width'] = float(sh[2]); p['height'] = float(sh[1]) * 39.3701
                else:
                    p['width'] = float(sh[1]) * 39.3701; p['height'] = float(sh[2])
                nfix += 1
print('fixed slivers:', nfix)
d = X.build(snap)
fl = FIL.load(SNAP)

def raster(rings):
    out = set()
    for j in range(ny):
        y = BOX[1] + j * STEP
        xs = []
        for rg in rings:
            m = len(rg)
            for a in range(m):
                x1, y1 = rg[a]; x2, y2 = rg[(a + 1) % m]
                if (y1 <= y < y2) or (y2 <= y < y1):
                    xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        xs.sort()
        for k in range(0, len(xs) - 1, 2):
            i0 = max(0, int(math.ceil((xs[k] - BOX[0]) / STEP - 1e-9)))
            i1 = int(math.floor((xs[k + 1] - BOX[0]) / STEP + 1e-9))
            for i in range(i0, i1 + 1):
                out.add((i, j))
    return out

def mains_of(net):
    pl = [(float(p['x']), float(p['y'])) for c in snap['components'] for p in (c.get('pads') or []) if p.get('net') == net]
    out = {}
    for i, (n, lay, rings, bb) in enumerate(fl):
        if n != net: continue
        sub = [(n, lay, rings, bb)]
        cnt = sum(1 for x, y in pl if FIL.inside(sub, n, lay, x, y))
        if lay not in out or cnt > out[lay][1]:
            out[lay] = (i, cnt, rings)
    return out

tracks_by_layer = {}
for (n, lay, x1, y1, x2, y2, w) in d['tracks']:
    tracks_by_layer.setdefault(lay, []).append((n, x1, y1, x2, y2, w))
pads_all = d['pads']; vias_all = d['vias']; holes_all = d['holes']

def seg_ok_fast(net, lay, ax, ay, bx, by):
    for (n, x1, y1, x2, y2, w) in tracks_by_layer.get(lay, ()):
        if n == net: continue
        if max(ax, bx) < min(x1, x2) - 20 or min(ax, bx) > max(x1, x2) + 20: continue
        if max(ay, by) < min(y1, y2) - 20 or min(ay, by) > max(y1, y2) + 20: continue
        if X.seg_seg((ax, ay, bx, by), (x1, y1, x2, y2)) - (6.0 + w) / 2.0 < X.CLR_TRK: return False
    for p in pads_all:
        if p[0] == net or p[1] not in (0, lay): continue
        if max(ax, bx) < p[2] - p[4] / 2 - 20 or min(ax, bx) > p[2] + p[4] / 2 + 20: continue
        if max(ay, by) < p[3] - p[5] / 2 - 20 or min(ay, by) > p[3] + p[5] / 2 + 20: continue
        if X.seg_pad_dist(p, ax, ay, bx, by, 6.0) < X.CLR_PAD: return False
    for (n, vx, vy, vd) in vias_all:
        if n == net: continue
        if abs(vx - (ax + bx) / 2) > 120 or abs(vy - (ay + by) / 2) > 120: continue
        if X.seg_pt(ax, ay, bx, by, vx, vy) - vd / 2.0 - 3.0 < X.CLR_VIA: return False
    return True

def via_ok_fast(net, x, y):
    r = 7.875
    for (n, lay, x1, y1, x2, y2, w) in d['tracks']:
        if n == net: continue
        if abs(x - (x1 + x2) / 2) > abs(x2 - x1) / 2 + 40 or abs(y - (y1 + y2) / 2) > abs(y2 - y1) / 2 + 40: continue
        if X.seg_pt(x1, y1, x2, y2, x, y) - w / 2.0 < r + X.CLR_VIA: return False
    for p in pads_all:
        if p[0] == net: continue
        if abs(p[2] - x) > p[4] / 2 + 40 or abs(p[3] - y) > p[5] / 2 + 40: continue
        if X.pad_dist(p, x, y) < r + X.CLR_PAD: return False
    for (n, vx, vy, vd) in vias_all:
        if n == net: continue
        if abs(vx - x) > 60 or abs(vy - y) > 60: continue
        if math.hypot(vx - x, vy - y) - vd / 2.0 < r + X.CLR_VIA: return False
    for (n, hx, hy, hd) in holes_all:
        if abs(hx - x) > 80 or abs(hy - y) > 80: continue
        if math.hypot(hx - x, hy - y) - (hd + 11.811) / 2.0 < X.CLR_HOLE: return False
    return x >= 19.875 and y >= 19.875 and x <= 3937.008 - 19.875 and y <= 3228.3465 - 19.875

def bfs(center, net, label):
    mains = mains_of(net)
    goals = {}
    for lay, (ei, cnt, rings) in mains.items():
        goals[lay] = raster(rings)
    print('\n=== %s %s mains=%s goals=%s' % (net, label, {k: (v[0], v[1]) for k, v in mains.items()}, {k: len(v) for k, v in goals.items()}))
    def who(x, y):
        return [(i, l) for i, (n, l, r, b) in enumerate(fl) if n == net and FIL.inside([(n, l, r, b)], n, l, x, y)]
    print('  孔归属:', who(*center))
    starts = set()
    for j in range(ny):
        y = BOX[1] + j * STEP
        for i in range(nx):
            x = BOX[0] + i * STEP
            if math.hypot(x - center[0], y - center[1]) <= 14:
                for lay in LAYERS: starts.add((i, j, lay))
    prev = {}; q = deque()
    for s in starts:
        if s not in prev: prev[s] = None; q.append(s)
    segc = {}; viac = {}
    def s_ok(lay, ax, ay, bx, by):
        k = (lay, ax, ay, bx, by)
        if k not in segc: segc[k] = seg_ok_fast(net, lay, ax, ay, bx, by)
        return segc[k]
    def v_ok(x, y):
        k = (x, y)
        if k not in viac: viac[k] = via_ok_fast(net, x, y)
        return viac[k]
    goalstate = None; seen = 0; t0 = time.time()
    while q:
        cur = q.popleft(); seen += 1
        i, j, lay = cur
        x, y = BOX[0] + i * STEP, BOX[1] + j * STEP
        if lay in goals and (i, j) in goals[lay] and math.hypot(x - center[0], y - center[1]) > 30:
            goalstate = cur; break
        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            nb = (i + di, j + dj, lay)
            if nb in prev: continue
            if not (0 <= nb[0] < nx and 0 <= nb[1] < ny): continue
            mx, my = BOX[0] + nb[0] * STEP, BOX[1] + nb[1] * STEP
            if mx < 16 or my < 16: continue
            if not s_ok(lay, x, y, mx, my): continue
            prev[nb] = cur; q.append(nb)
        if v_ok(x, y):
            for nl in LAYERS:
                if nl == lay: continue
                nb = (i, j, nl)
                if nb not in prev: prev[nb] = cur; q.append(nb)
    print(' visited=%d goal=%s (%.1fs)' % (seen, goalstate, time.time() - t0))
    if not goalstate: return None
    pts = []; c = goalstate
    while c is not None:
        i, j, lay = c; pts.append((BOX[0] + i * STEP, BOX[1] + j * STEP, lay)); c = prev[c]
    pts.reverse()
    merged = [pts[0]]
    for a, b, c2 in zip(pts, pts[1:], pts[2:] + [None]):
        if c2 is None: merged.append(b)
        elif a[2] == b[2] == c2[2] and (a[0] == b[0] == c2[0] or a[1] == b[1] == c2[1]): continue
        else: merged.append(b)
    segs = []
    for a, b in zip(merged, merged[1:]):
        if a[2] == b[2] and (a[0], a[1]) != (b[0], b[1]):
            segs.append({'net': net, 'layer': a[2], 'x1': float(a[0]), 'y1': float(a[1]), 'x2': float(b[0]), 'y2': float(b[1])})
    vias = sorted(set((round(x, 1), round(y, 1)) for x, y, l in merged))
    vias = [v for v in vias if v_ok(*v)]
    # 新增孔互距复验
    bad = []
    for s in segs:
        b = X.seg_bad(d, net, s['layer'], s['x1'], s['y1'], s['x2'], s['y2'], 6.0)
        if b: bad.append((s, b[:3]))
    for vi, (vx, vy) in enumerate(vias):
        for (wx, wy) in vias[:vi]:
            dist = math.hypot(vx - wx, vy - wy) - 11.811
            if dist < X.CLR_HOLE:
                bad.append((('via-via', vx, vy, wx, wy), round(dist, 2)))
        b = [t for t in X.via_bad(d, net, vx, vy) if not (t[0] == 'hole' and abs(t[2] + 11.81) < 0.1)]
        if b: bad.append((('via', vx, vy), b[:3]))
    print(' segs=%d vias=%d bad=%d' % (len(segs), len(vias), len(bad)))
    for s in segs: print('  L%-2d (%.0f,%.0f)->(%.0f,%.0f)' % (s['layer'], s['x1'], s['y1'], s['x2'], s['y2']))
    print('  vias:', vias)
    for b in bad[:4]: print('  BAD:', b)
    return {'segs': segs, 'vias': vias, 'bad': bad}

targets = [((2076.0, 1104.0), '+5V', 'via2076'), ((2110.0, 816.8), '+5V', 'via2110'),
           ((1991.8, 534.0), 'GND', 'via1991'), ((2036.0, 880.0), 'GND', 'via2036'),
           ((2110.0, 905.2), 'GND', 'via2110g'), ((2114.0, 1254.2), 'GND', 'via2114')]
out = {}
for cen, net, lab in targets:
    r = bfs(cen, net, lab)
    out[lab] = (r and {'segs': r['segs'], 'vias': r['vias']})
json.dump(out, open('.work_route_20261205/bridge/B08A_FC1_b4_bfs_paths.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('\nsaved')
