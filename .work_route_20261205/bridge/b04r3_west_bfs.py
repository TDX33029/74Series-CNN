#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-3 西部 +VLED 两焊盘(J1.9/J1.10) 多层 BFS 到主填充 entry30。
离线只读：快照 .work_route_20261205/bridge/B04R_CONV1-3_snap_after6.json
输出桥路段+过孔（step10 栅格，合并共线），最终用 exact_clr 全量 seg_bad/via_bad 复验。
"""
import json, math, os, sys, time
from collections import deque
ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT); sys.path.insert(0, os.path.join(ROOT, 'work'))
import exact_clr as X
import fills as FIL

SNAP = '.work_route_20261205/bridge/B04R_CONV1-3_snap_after6.json'
NET = '+VLED'
LAYERS = (1, 2, 15, 16, 17, 18)
STEP = 10.0
BOX = (0.0, 0.0, 1750.0, 1950.0)   # x0,y0,x1,y1

snap = json.load(open(SNAP, encoding='utf-8'))
d = X.build(snap)
fl = FIL.load(SNAP)
entry30 = None
for i, (net, lay, rings, bb) in enumerate(fl):
    if net == NET:
        sub = [(net, lay, rings, bb)]
        pads_in = sum(1 for c in snap['components'] for p in (c.get('pads') or [])
                      if p.get('net') == NET and FIL.inside(sub, NET, lay, float(p['x']), float(p['y'])))
        print('entry%d L%d pads=%d bbox=%s rings=%d' % (i, lay, pads_in, tuple(round(v) for v in bb), len(rings)))
        if lay == 18 and entry30 is None and pads_in >= 8:
            entry30 = (i, rings)
print('main entry:', entry30[0] if entry30 else None)

# ---- 栅格化 entry30（扫描线奇偶）----
rings30 = entry30[1]
def raster_inside(x, y):
    hit = False
    for rg in rings30:
        n = len(rg)
        for a in range(n):
            x1, y1 = rg[a]; x2, y2 = rg[(a + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                if x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                    hit = not hit
    return hit

nx = int((BOX[2] - BOX[0]) / STEP) + 1
ny = int((BOX[3] - BOX[1]) / STEP) + 1
goal18 = set()
t0 = time.time()
for j in range(ny):
    y = BOX[1] + j * STEP
    xs = []
    for rg in rings30:
        n = len(rg)
        for a in range(n):
            x1, y1 = rg[a]; x2, y2 = rg[(a + 1) % n]
            if (y1 <= y < y2) or (y2 <= y < y1):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
    xs.sort()
    for k in range(0, len(xs) - 1, 2):
        i0 = max(0, int(math.ceil((xs[k] - BOX[0]) / STEP - 1e-9)))
        i1 = min(nx - 1, int(math.floor((xs[k + 1] - BOX[0]) / STEP + 1e-9)))
        for i in range(i0, i1 + 1):
            goal18.add((i, j))
print('栅格化 entry30: %d 格, %.1fs' % (len(goal18), time.time() - t0))
for pt in [(155, 514), (199, 614), (3472.6, 633)]:
    print(' 点', pt, 'inside=', raster_inside(*pt) if pt[0] < 1750 else '框外')

# ---- 快速碰撞预筛 ----
tracks_by_layer = {}
for (n, lay, x1, y1, x2, y2, w) in d['tracks']:
    tracks_by_layer.setdefault(lay, []).append((n, x1, y1, x2, y2, w))
pads_all = d['pads']; vias_all = d['vias']; holes_all = d['holes']

def seg_ok_fast(net, lay, ax, ay, bx, by):
    for (n, x1, y1, x2, y2, w) in tracks_by_layer.get(lay, ()):
        if n == net: continue
        if max(ax, bx) < min(x1, x2) - 20 or min(ax, bx) > max(x1, x2) + 20: continue
        if max(ay, by) < min(y1, y2) - 20 or min(ay, by) > max(y1, y2) + 20: continue
        dist = X.seg_seg((ax, ay, bx, by), (x1, y1, x2, y2)) - (6.0 + w) / 2.0
        if dist < X.CLR_TRK: return False
    for p in pads_all:
        if p[0] == net or p[1] not in (0, lay): continue
        if max(ax, bx) < p[2] - p[4] / 2 - 20 or min(ax, bx) > p[2] + p[4] / 2 + 20: continue
        if max(ay, by) < p[3] - p[5] / 2 - 20 or min(ay, by) > p[3] + p[5] / 2 + 20: continue
        if X.seg_pad_dist(p, ax, ay, bx, by, 6.0) < X.CLR_PAD: return False
    for (n, vx, vy, vd) in vias_all:
        if n == net: continue
        if abs(vx - (ax + bx) / 2) > 120 or abs(vy - (ay + by) / 2) > 120: continue
        dist = X.seg_pt(ax, ay, bx, by, vx, vy) - vd / 2.0 - 3.0
        if dist < X.CLR_VIA: return False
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

# ---- 岛定义 ----
def get_pad(des, pin):
    for c in snap['components']:
        if c.get('designator') == des:
            for p in c.get('pads') or []:
                if str(p.get('padNumber')) == pin:
                    return float(p['x']), float(p['y'])
    return None

def island_tracks(pad_xy):
    """与给定焊盘中心点重合的同网线段（起点在焊盘上的）。"""
    out = []
    for l in snap['copper']['lines']:
        if l.get('net') != NET: continue
        x1, y1, x2, y2 = float(l['startX']), float(l['startY']), float(l['endX']), float(l['endY'])
        if (abs(x1 - pad_xy[0]) < 1 and abs(y1 - pad_xy[1]) < 1) or (abs(x2 - pad_xy[0]) < 1 and abs(y2 - pad_xy[1]) < 1):
            out.append((int(l['layer']), x1, y1, x2, y2, str(l.get('primitiveId'))))
    return out

def bfs(pad_des, pad_pin, extra_goals):
    pc = get_pad(pad_des, pad_pin)
    print('\n=== %s.%s center=%s island tracks=%s' % (pad_des, pad_pin, pc, island_tracks(pc)))
    starts = set()
    for j in range(ny):
        y = BOX[1] + j * STEP
        for i in range(nx):
            x = BOX[0] + i * STEP
            r = math.hypot(x - pc[0], y - pc[1])
            if 23.0 <= r <= 31.0:
                for lay in LAYERS: starts.add((i, j, lay))
    # 岛线段上格点已由焊盘环出发覆盖（线段起点在焊盘上），另加线段终点邻域
    for (lay, x1, y1, x2, y2, pid) in island_tracks(pc):
        for t in (0.0, 0.25, 0.5, 0.75, 1.0):
            gx, gy = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
            i, j = round((gx - BOX[0]) / STEP), round((gy - BOX[1]) / STEP)
            if 0 <= i < nx and 0 <= j < ny: starts.add((i, j, lay))
    print(' starts:', len(starts))
    goals = goal18 | extra_goals
    prev = {}
    q = deque()
    for s in starts:
        if s not in prev: prev[s] = None; q.append(s)
    segcache = {}; viacache = {}
    def s_ok(lay, ax, ay, bx, by):
        k = (lay, ax, ay, bx, by)
        if k not in segcache: segcache[k] = seg_ok_fast(NET, lay, ax, ay, bx, by)
        return segcache[k]
    def v_ok(x, y):
        k = (x, y)
        if k not in viacache: viacache[k] = via_ok_fast(NET, x, y)
        return viacache[k]
    goalstate = None; seen = 0
    while q:
        cur = q.popleft(); seen += 1
        i, j, lay = cur
        if lay == 18 and (i, j) in goals:
            goalstate = cur; break
        x, y = BOX[0] + i * STEP, BOX[1] + j * STEP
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
            segs.append({'net': NET, 'layer': a[2], 'x1': a[0], 'y1': a[1], 'x2': b[0], 'y2': b[1]})
    vias = sorted(set((round(x, 1), round(y, 1)) for x, y, l in merged))
    vias = [v for v in vias if v_ok(*v)]
    # 全量复验
    bad = []
    for s in segs:
        b = X.seg_bad(d, NET, s['layer'], s['x1'], s['y1'], s['x2'], s['y2'], 6.0)
        b = [t for t in b]
        if b: bad.append((s, b[:3]))
    for (vx, vy) in vias:
        b = X.via_bad(d, NET, vx, vy)
        b = [t for t in b if not (t[0] == 'hole' and abs(t[2] + 11.81) < 0.1)]
        if b: bad.append((('via', vx, vy), b[:3]))
    print(' merged segs=%d vias=%d 全量复验bad=%d' % (len(segs), len(vias), len(bad)))
    for s in segs: print('  L%-2d (%.0f,%.0f)->(%.0f,%.0f)' % (s['layer'], s['x1'], s['y1'], s['x2'], s['y2']))
    print('  vias:', vias)
    for b in bad[:5]: print('  BAD:', b)
    goalpts = set()
    for s in segs:
        goalpts.add((round(s['x1'] / STEP), round(s['y1'] / STEP)))
        goalpts.add((round(s['x2'] / STEP), round(s['y2'] / STEP)))
    return {'segs': segs, 'vias': vias, 'bad': bad, 'goalpts': goalpts}

r9 = bfs('J1', '9', set())
extra = set()
if r9: extra = r9['goalpts']
r10 = bfs('J1', '10', extra)
out = {'J1_9': ({'segs': r9['segs'], 'vias': r9['vias']} if r9 else None),
       'J1_10': ({'segs': r10['segs'], 'vias': r10['vias']} if r10 else None)}
json.dump(out, open('.work_route_20261205/bridge/B04R_CONV1-3_west_plan.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('\nsaved plan')
