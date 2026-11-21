#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段A局部优化：v1基础上做列x平移 + 逐芯片y微调，兼顾>=10mil焊盘间隙与排针对齐。纯离线。"""
import sys, os, json, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from gaplib import CS, L, u_pads, pad_r, ideal_y
from fastgap import U_DES, min_gap

IDX = {d: i for i, d in enumerate(U_DES)}
v1 = json.load(open('tools/B08_batch/plans/B08-3_FC1/layout.json', encoding='utf-8'))
BASE_X = np.array([v1[d]['x'] for d in U_DES])
BASE_Y = np.array([v1[d]['y'] for d in U_DES])
COLX = [375.0, 758.2, 1138.3, 1532.0, 1968.8, 2348.9, 2890.0, 3267.0]
COL_OF = {}
for ci, cx in enumerate(COLX):
    for d in U_DES:
        if abs(v1[d]['x'] - cx) < 1:
            COL_OF[d] = ci
COLIDX = np.array([COL_OF[d] for d in U_DES])
COLS = [[d for d in U_DES if COL_OF[d] == ci] for ci in range(8)]

IDEAL = ideal_y()
IDEAL['U9063'] = IDEAL['U9064'] = -2295.0
IDEAL['U9071'] = -1258.9
TARGET = 10.3
W_IDEAL = 2e-7
W_X = 0.004

# SMD 固定点（phase B 用 v1 值）
smd = []
for c in CS.values():
    if c['des'] in v1 and c['des'].startswith(('Q', 'R')):
        v = v1[c['des']]
        delta = v['rot'] - c['rot']
        for p in c['pins']:
            ox, oy = p['x'] - c['x'], p['y'] - c['y']
            if abs(delta) > 0.01:  # rot90: (-oy, ox)
                rx, ry = -oy, ox
            else:
                rx, ry = ox, oy
            smd.append((v['x'] + rx, v['y'] + ry, pad_r(p)))
smd = np.array(smd)

# 预计算每U焊盘局部(rot90)
LOC = {}
for d in U_DES:
    LOC[d] = np.array([[p[0], p[1], p[2]] for p in u_pads(d, 0, 0, 90)])

def decode(v):
    dx = v[:8]; dy = v[8:]
    x = BASE_X + dx[COLIDX]
    y = BASE_Y + dy
    return x, y

def body_pen(y):
    """列内本体间隙>=4.5"""
    pen = 0.0
    for col in COLS:
        ys = sorted([(y[IDX[d]], L[d]) for d in col], reverse=True)
        for k in range(len(ys)-1):
            y1, l1 = ys[k]; y2, l2 = ys[k+1]
            gap = (y1 - l1/2) - (y2 + l2/2)
            if gap < 4.5:
                pen += (4.5 - gap) ** 2 * 30
    return pen

def edge_pen(x, y):
    pen = 0.0
    for oi, d in enumerate(U_DES):
        pts = LOC[d]; pts = pts.copy(); pts[:, 0] += x[oi]; pts[:, 1] += y[oi]
        px, py, r = pts[:, 0], pts[:, 1], pts[:, 2]
        if np.any(px - r < 11.8) or np.any(px + r > 3925.2) or np.any(py + r > -11.8) or np.any(py - r < -3216.2):
            pen += 500
        for jx in (45, 145):
            jy = -70 + np.round((py + 70) / 100) * 100
            ok = (-3170 <= jy) & (jy <= -70)
            if np.any(ok & (np.hypot(px - jx, py - jy) - r - 31.5 < 8)):
                pen += 200
    return pen

def thsmd(x, y):
    mn = 1e9
    for oi, d in enumerate(U_DES):
        pts = LOC[d]; px = pts[:, 0] + x[oi]; py = pts[:, 1] + y[oi]; r = pts[:, 2]
        dd = np.sqrt((px[:, None] - smd[None, :, 0])**2 + (py[:, None] - smd[None, :, 1])**2) - r[:, None] - smd[None, :, 2]
        mn = min(mn, float(dd.min()))
    return mn

def score(v):
    x, y = decode(v)
    g, _, _ = min_gap(x, y)
    dev = 0.0
    for oi, d in enumerate(U_DES):
        if IDEAL.get(d) is not None:
            dev += (y[oi] - IDEAL[d]) ** 2
    p = W_IDEAL * dev + W_X * np.sum(v[:8] ** 2) + body_pen(y) + edge_pen(x, y)
    gth = thsmd(x, y)
    if gth < 2:
        p += (2 - gth) ** 2 * 20
    return g - p - max(0, TARGET - g) ** 2 * 30

# 初始
v = np.zeros(32)
print('initial score=%.3f gap=%.3f' % (score(v), min_gap(*decode(v))[0]))
t0 = time.time()
rng = random.Random(7)
best = score(v)
# 多轮坐标上升
for sweep in range(14):
    improved = False
    order = list(range(32))
    rng.shuffle(order)
    for k in order:
        cur = v[k]
        cands = [cur]
        step = 14 if k < 8 else 9
        for s in range(-3, 4):
            if s == 0: continue
            nv = cur + s * step
            if k < 8:
                if nv < -38 or nv > 38: continue
            else:
                if nv < -32 or nv > 32: continue
            cands.append(nv)
        bestv, bests = cur, score(v)
        for c in cands:
            v[k] = c
            s_ = score(v)
            if s_ > bests:
                bests, bestv = s_, c
        v[k] = bestv
        if bestv != cur:
            improved = True; best = bests
    x, y = decode(v)
    g, pair, _ = min_gap(x, y)
    print(' sweep%2d score=%.3f gap=%.3f th=%.2f devW=%.1f dx=%s' % (
        sweep, best, g, thsmd(x, y), W_IDEAL*sum((y[IDX[d]]-IDEAL[d])**2 for d in U_DES if IDEAL.get(d) is not None),
        np.round(v[:8],1)))
    if g >= TARGET and sweep >= 5:
        # 继续优化deviation但保持gap
        pass
    if not improved and g >= TARGET:
        break

x, y = decode(v)
g, pair, _ = min_gap(x, y)
print('\nFINAL gap=%.4f %s<->%s th=%.2f' % (g, U_DES[pair[0]], U_DES[pair[1]], thsmd(x, y)))
json.dump({'x': x.tolist(), 'y': y.tolist(), 'v': v.tolist(), 'min_gap': g},
          open('scratch_b083_offline/A_jitter_result.json', 'w', encoding='utf-8'))
for ci, col in enumerate(COLS):
    print(' c%d x=%.1f: %s' % (ci+1, x[IDX[col[0]]],
          ' '.join('%s(%.1f)' % (d, y[IDX[d]]) for d in sorted(col, key=lambda d:-y[IDX[d]]))))
