#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B10b3 +5V对象连通分量分析（离线，只读snap_now）。
节点: 焊盘/线/孔/填充条目；边: 几何重叠（线段交焊盘圈/线段端点距/孔圈交线/点在填充内）。
只判连通关系，不下结论改板。输出六处未连对象所在分量大小与主分量最近成员。
"""
import json, math, os, sys
ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT); sys.path.insert(0, os.path.join(ROOT, 'work'))
import exact_clr as X, fills as FIL

SNAP = '.work_route_20261205/bridge/B10A_ARGMAX_b3_snap_now.json'
NET = '+5V'
snap = json.load(open(SNAP, encoding='utf-8'))
d = X.build(snap)
fl = FIL.load(SNAP)
entries = [(i, lay, rings, bb) for i, (n, lay, rings, bb) in enumerate(fl) if n == NET]

# 节点表
nodes = []   # (kind, key, ...) kind: pad/track/via/fill
def add(kind, key, data):
    nodes.append((kind, key, data))
padidx = {}
for c in snap['components']:
    for p in c.get('pads') or []:
        if p.get('net') == NET:
            k = '%s.%s' % (c.get('designator'), p.get('padNumber'))
            padidx[k] = len(nodes)
            add('pad', k, (float(p['x']), float(p['y']), float(p.get('width') or 10), float(p.get('height') or 10), int(p.get('layer') or 0)))
trkidx = {}
for l in snap['copper']['lines']:
    if l.get('net') == NET:
        k = str(l.get('primitiveId'))
        trkidx[k] = len(nodes)
        add('track', k[:8], (int(l['layer']), float(l['startX']), float(l['startY']), float(l['endX']), float(l['endY'])))
viaidx = {}
for v in snap['copper']['vias']:
    if v.get('net') == NET:
        k = str(v.get('primitiveId'))
        viaidx[k] = len(nodes)
        add('via', k[:8], (float(v['x']), float(v['y'])))
fillidx = {}
for (i, lay, rings, bb) in entries:
    fillidx[i] = len(nodes)
    add('fill', 'e%d@L%d' % (i, lay), (lay, rings, bb))
print('nodes:', len(nodes))

parent = list(range(len(nodes)))
def find(a):
    while parent[a] != a:
        parent[a] = parent[parent[a]]; a = parent[a]
    return a
def union(a, b):
    ra, rb = find(a), find(b)
    if ra != rb: parent[ra] = rb

def pt_in_pad(x, y, pad):
    px, py, pw, ph, _ = pad
    return abs(x - px) <= pw / 2 + 1 and abs(y - py) <= ph / 2 + 1

def seg_hits_pad(ax, ay, bx, by, pad):
    px, py, pw, ph, _ = pad
    # 采样
    L = math.hypot(bx - ax, by - ay)
    n = max(2, int(L / 3) + 1)
    for t in range(n + 1):
        x = ax + (bx - ax) * t / n; y = ay + (by - ay) * t / n
        if pt_in_pad(x, y, pad): return True
    return False

# track-pad / track-track(端点重叠或相交) / via-track(孔圈交线) / via-pad / fill-对象(点在条目内)
N = len(nodes)
for a in range(N):
    ka, keya, da = nodes[a]
    for b in range(a + 1, N):
        kb, keyb, db = nodes[b]
        hit = False
        if ka == 'pad' and kb == 'track':
            lay, x1, y1, x2, y2 = db
            if da[4] in (0, 12, lay) and seg_hits_pad(x1, y1, x2, y2, da): hit = True
        elif ka == 'track' and kb == 'pad':
            lay, x1, y1, x2, y2 = da
            if db[4] in (0, 12, lay) and seg_hits_pad(x1, y1, x2, y2, db): hit = True
        elif ka == 'track' and kb == 'track':
            if da[0] == db[0] and X.seg_seg(da[1:], db[1:]) < 1.0: hit = True
        elif ka == 'via' and kb == 'track':
            lay, x1, y1, x2, y2 = db
            if X.seg_pt(x1, y1, x2, y2, da[0], da[1]) <= 7.9: hit = True
        elif ka == 'track' and kb == 'via':
            lay, x1, y1, x2, y2 = da
            if X.seg_pt(x1, y1, x2, y2, db[0], db[1]) <= 7.9: hit = True
        elif ka == 'via' and kb == 'pad':
            if math.hypot(da[0] - db[0], da[1] - db[1]) <= max(db[2], db[3]) / 2 + 7.9: hit = True
        elif ka == 'pad' and kb == 'via':
            if math.hypot(db[0] - da[0], db[1] - da[1]) <= max(da[2], da[3]) / 2 + 7.9: hit = True
        elif ka == 'fill' and kb == 'pad':
            if FIL.inside([(NET, da[0], da[1], da[2])], NET, da[0], db[0], db[1]): hit = True
        elif ka == 'pad' and kb == 'fill':
            if FIL.inside([(NET, db[0], db[1], db[2])], NET, db[0], da[0], da[1]): hit = True
        elif ka == 'fill' and kb == 'track':
            if da[0] == db[0]:
                for (x, y) in ((db[1], db[2]), (db[3], db[4])):
                    if FIL.inside([(NET, da[0], da[1], da[2])], NET, da[0], x, y): hit = True; break
        elif ka == 'track' and kb == 'fill':
            if db[0] == da[0]:
                for (x, y) in ((da[1], da[2]), (da[3], da[4])):
                    if FIL.inside([(NET, db[0], db[1], db[2])], NET, db[0], x, y): hit = True; break
        elif ka == 'fill' and kb == 'via':
            if FIL.inside([(NET, da[0], da[1], da[2])], NET, da[0], db[0], db[1]): hit = True
        elif ka == 'via' and kb == 'fill':
            if FIL.inside([(NET, db[0], db[1], db[2])], NET, db[0], da[0], da[1]): hit = True
        if hit: union(a, b)

comps = {}
for i in range(N):
    comps.setdefault(find(i), []).append(i)
ordered = sorted(comps.values(), key=lambda g: -len(g))
print('分量数:', len(ordered), '大小:', [len(g) for g in ordered[:10]])
for ci, g in enumerate(ordered[:6]):
    print('--- comp%d (%d节点):' % (ci, len(g)))
    for i in g[:30]:
        print('   ', nodes[i][0], nodes[i][1])

watch = ['J20901.7', 'R301.1', 'U13205.16']
for w in watch:
    if w in padidx:
        r = find(padidx[w])
        sz = [len(g) for g in ordered if find(g[0]) == r]
        print(w, '分量大小=', sz, '成员=', [nodes[i][1] for i in comps[r][:20]])
json.dump({str(fn): [nodes[i][1] for i in g] for fn, g in comps.items()}, open('.work_route_20261205/bridge/B10A_ARGMAX_b3_comps.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('saved comps')
