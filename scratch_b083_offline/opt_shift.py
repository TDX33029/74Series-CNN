#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段A快速优化：在v1基础上对8列做整体x/y平移，最大化同层焊盘净距。纯离线。"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import differential_evolution
from gaplib import CS, L, u_pads, pad_r, ideal_y
from fastgap import U_DES, min_gap, P_DX, P_DY, P_R, P_NET, P_OWN, OWN_ALL, PI, PJ, RI, RJ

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

IDEAL = ideal_y()
IDEAL['U9063'] = IDEAL['U9064'] = -2295.0
IDEAL['U9071'] = -1258.9
TARGET = 10.8

# --- TH(U layer1) vs SMD(Q/R/RP layer2) 最近净距（向量化） ---
smd_pts = []
for c in CS.values():
    if c['des'].startswith(('Q', 'R')) and c['des'] in v1:
        v = v1[c['des']]
        for p in c['pins']:
            smd_pts.append((v['x'] + (p['x'] - c['x']), v['y'] + (p['y'] - c['y']), pad_r(p), c['des']))
smd = np.array([[a, b, r] for a, b, r, _ in smd_pts])

def thsmd_min_gap(x, y):
    ux = x[OWN_ALL] + P_DX; uy = y[OWN_ALL] + P_DY
    dx = ux[:, None] - smd[None, :, 0]
    dy = uy[:, None] - smd[None, :, 1]
    d = np.sqrt(dx*dx + dy*dy) - P_R[:, None] - smd[None, :, 2]
    return float(np.min(d))

def apply(v):
    dx = v[:8]; dy = v[8:16]
    x = BASE_X + dx[COLIDX]
    y = BASE_Y + dy[COLIDX]
    return x, y

def penalty(x, y):
    pen = 0.0
    # 板框/越界（焊盘外沿边距≥11.8）
    for oi, d in enumerate(U_DES):
        for (px, py, r, net) in u_pads(d, x[oi], y[oi], 90):
            if px - r < 11.8 or px + r > 3937 - 11.8 or py + r > -11.8 or py - r < -3216.2:
                pen += 200.0
    # 排针 J 间隙：J pins x in {45,145} y -70..-3170 r=31.5
    for oi, d in enumerate(U_DES):
        for (px, py, r, net) in u_pads(d, x[oi], y[oi], 90):
            for jx in (45, 145):
                # J pin y 为 -70..-3170 每100，取最近
                jy = -70 + round((py + 70) / 100) * 100
                if -3170 <= jy <= -70:
                    if np.hypot(px - jx, py - jy) - r - 31.5 < 10:
                        pen += 100.0
    # LED 间隙：LED x=3845.5 r=27.55
    for oi, d in enumerate(U_DES):
        for (px, py, r, net) in u_pads(d, x[oi], y[oi], 90):
            if abs(px - 3845.5) < 60:
                if 3845.5 - 27.55 - r - px < 10:
                    pen += 100.0
    # TH-SMD 真实重叠
    g = thsmd_min_gap(x, y)
    if g < 2:
        pen += (2 - g) ** 2 * 20
    # 偏离理想 y（弱）
    for oi, d in enumerate(U_DES):
        if IDEAL.get(d) is not None:
            pen += 0.0004 * (y[oi] - IDEAL[d]) ** 2
    # 平移量惩罚（弱）
    pen += 0.01 * np.sum(v[:16] ** 2) if False else 0
    return pen

def objective(v):
    x, y = apply(v)
    g, _, _ = min_gap(x, y)
    p = penalty(x, y)
    p += 0.005 * np.sum(v ** 2)
    if g >= TARGET:
        return p + 0.1 * (TARGET - g) ** 2
    return p + (TARGET - g) ** 2 * 1000

bounds = [(-35, 35)] * 8 + [(-70, 70)] * 8
t0 = time.time()
res = differential_evolution(objective, bounds, seed=1, maxiter=120, popsize=8,
                             tol=1e-10, mutation=(0.4, 1.0), recombination=0.85,
                             polish=False, disp=False)
print('DE %.1fs fun=%.4f' % (time.time()-t0, res.fun))
x, y = apply(res.x)
g, pair, _ = min_gap(x, y)
print('min U-U gap=%.4f  %s<->%s  THSMD=%.2f pen=%.3f' % (
    g, U_DES[pair[0]], U_DES[pair[1]], thsmd_min_gap(x, y), penalty(x, y)))
print('dx=', np.round(res.x[:8], 2))
print('dy=', np.round(res.x[8:], 2))
json.dump({'x': x.tolist(), 'y': y.tolist(), 'dx': res.x[:8].tolist(), 'dy': res.x[8:].tolist(),
           'min_gap': g}, open('scratch_b083_offline/A_shift_result.json', 'w', encoding='utf-8'))
for ci, cx in enumerate(COLX):
    ds = [d for d in U_DES if COL_OF[d] == ci]
    print(' c%d x=%.1f: %s' % (ci+1, x[IDX[ds[0]]], ' '.join('%s(%.1f)' % (d, y[IDX[d]]) for d in sorted(ds, key=lambda d:-y[IDX[d]]))))
