#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B10b3 六簇 +5V 多层BFS桥。终点=原生DRC未报未连的+5V对象格(焊盘/线/孔,逐格精确判定)。
起点=每簇disc对象邻域(盘环/孔心/端点)。快速预筛 + exact_clr全量复验(修正模型)。
"""
import json, math, os, sys, time
from collections import deque
ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT); sys.path.insert(0, os.path.join(ROOT, 'work'))
import exact_clr as X

SNAP = '.work_route_20261205/bridge/B10A_ARGMAX_b3_snap_now.json'
NET = '+5V'
LAYERS = (1, 2, 15, 16, 17, 18)
STEP = 10.0
BOX = (0.0, 0.0, 3937.0, 3228.0)
nx = int((BOX[2] - BOX[0]) / STEP) + 1
ny = int((BOX[3] - BOX[1]) / STEP) + 1

snap = json.load(open(SNAP, encoding='utf-8'))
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
d = X.build(snap)
disc = json.load(open('.work_route_20261205/bridge/B10A_ARGMAX_b3_disc_now.json'))
disc_ids = set()
for v in disc.get('violations') or []:
    disc_ids.update(v.get('objs') or [])
print('disc objects:', len(disc_ids))

# 终点格: 未被报的+5V焊盘中心格/线段格/过孔格
goal_by_layer = {lay: set() for lay in LAYERS}
def add_goal_circle(cx, cy, r, lays):
    for j in range(ny):
        y = BOX[1] + j * STEP
        if abs(y - cy) > r: continue
        for i in range(nx):
            x = BOX[0] + i * STEP
            if math.hypot(x - cx, y - cy) <= r:
                for lay in lays: goal_by_layer[lay].add((i, j))
def add_goal_seg(x1, y1, x2, y2, lay):
    L = math.hypot(x2 - x1, y2 - y1)
    n = max(2, int(L / STEP) + 1)
    for t in range(n + 1):
        x = x1 + (x2 - x1) * t / n; y = y1 + (y2 - y1) * t / n
        i, j = round((x - BOX[0]) / STEP), round((y - BOX[1]) / STEP)
        goal_by_layer[lay].add((i, j))
comps=json.load(open(os.path.join(ROOT,'.work_route_20261205/bridge/B10A_ARGMAX_b3_comps.json'),encoding='utf-8'))
main_names=set()
for kk,vv in comps.items():
    # comp0/comp1 是最大两分量: 按成员数>=40判定
    if len(vv)>=40: main_names.update(vv)
def in_main(kind_name):
    return kind_name in main_names
for c in snap['components']:
    for p in c.get('pads') or []:
        pname='%s.%s'%(c.get('designator'),p.get('padNumber'))
        if p.get('net') == NET and str(p.get('primitiveId')) not in disc_ids and in_main(pname):
            layp = int(p.get('layer') or 0)
            lays = LAYERS if layp in (0, 12) else (layp,)
            add_goal_circle(float(p['x']), float(p['y']), 16, lays)
for l in snap['copper']['lines']:
    if l.get('net') == NET and str(l.get('primitiveId')) not in disc_ids and in_main(str(l.get('primitiveId'))[:8]):
        add_goal_seg(float(l['startX']), float(l['startY']), float(l['endX']), float(l['endY']), int(l['layer']))
for v in snap['copper']['vias']:
    if v.get('net') == NET and str(v.get('primitiveId')) not in disc_ids and in_main(str(v.get('primitiveId'))[:8]):
        add_goal_circle(float(v['x']), float(v['y']), 16, LAYERS)
print('goal cells:', {k: len(v) for k, v in goal_by_layer.items()})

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

def bfs(center, label, rad=16):
    print('\n=== %s %s' % (label, center))
    starts = set()
    for j in range(ny):
        y = BOX[1] + j * STEP
        for i in range(nx):
            x = BOX[0] + i * STEP
            if math.hypot(x - center[0], y - center[1]) <= rad:
                for lay in LAYERS: starts.add((i, j, lay))
    prev = {}; q = deque()
    for s in starts:
        if s not in prev: prev[s] = None; q.append(s)
    segc = {}; viac = {}
    def s_ok(lay, ax, ay, bx, by):
        k = (lay, ax, ay, bx, by)
        if k not in segc: segc[k] = seg_ok_fast(NET, lay, ax, ay, bx, by)
        return segc[k]
    def v_ok(x, y):
        k = (x, y)
        if k not in viac: viac[k] = via_ok_fast(NET, x, y)
        return viac[k]
    goalstate = None; seen = 0; t0 = time.time()
    while q:
        cur = q.popleft(); seen += 1
        i, j, lay = cur
        if (i, j) in goal_by_layer.get(lay, ()):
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
            segs.append({'net': NET, 'layer': a[2], 'x1': float(a[0]), 'y1': float(a[1]), 'x2': float(b[0]), 'y2': float(b[1])})
    vias = sorted(set((round(x, 1), round(y, 1)) for x, y, l in merged))
    vias = [v for v in vias if v_ok(*v)]
    bad = []
    for s in segs:
        b = X.seg_bad(d, NET, s['layer'], s['x1'], s['y1'], s['x2'], s['y2'], 6.0)
        if b: bad.append((s, b[:3]))
    for (vx, vy) in vias:
        b = [t for t in X.via_bad(d, NET, vx, vy) if not (t[0] == 'hole' and abs(t[2] + 11.81) < 0.1)]
        if b: bad.append((('via', vx, vy), b[:3]))
    print(' segs=%d vias=%d bad=%d' % (len(segs), len(vias), len(bad)))
    for s in segs: print('  L%-2d (%.0f,%.0f)->(%.0f,%.0f)' % (s['layer'], s['x1'], s['y1'], s['x2'], s['y2']))
    print('  vias:', vias)
    for b in bad[:4]: print('  BAD:', b)
    return {'segs': segs, 'vias': vias, 'bad': bad}

targets = [((155.04, 364.17), 'J20901_7'), ((461.46, 456.0), 'R301_1'), ((1364.0, 536.0), 'via1364'),
           ((1740.17, 790.3), 'U13205_16'), ((1339.0, 1788.1), 'via1339'), ((1740.0, 1223.0), 'via1740')]
out = {}
for cen, lab in targets:
    r = bfs(cen, lab)
    out[lab] = (r and {'segs': r['segs'], 'vias': r['vias']})
json.dump(out, open('.work_route_20261205/bridge/B10A_ARGMAX_b3_bfs_paths2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('\nsaved')
