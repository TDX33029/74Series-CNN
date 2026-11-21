#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B09-2_FC2 阶段A：26片U分8列，rot90，寻找同层不同net焊盘净距>=10.5mil 且本体零重叠的布局。纯离线。"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import differential_evolution
from gaplib import CS, L, W, pad_r, ideal_y
from fastgap import U_DES, min_gap

IDX = {d: i for i, d in enumerate(U_DES)}

# ---- 列分配（信号流: 输入DIP16 -> 锁存PDIP20 -> FC核心PDIP28 -> 输出DIP16）----
COLS = [
    ['U9253','U9254','U9255','U9256'],          # C1 DIP16 L20.4 x4 (A2/B2 输入, Jnet=5)
    ['U9259','U9260','U9261','U9262'],          # C2 DIP16 L20.4 x4 (A3/B3 输入, Jnet=5)
    ['U9251','U9252','U9341'],                  # C3 PDIP20 x2 + DIP14 x1
    ['U9257','U9258','U9285'],                  # C4 PDIP20 x2 + DIP16 x1
    ['U9267','U9268'],                          # C5 PDIP28 x2 (P3, A2/B2 core)
    ['U9269','U9270'],                          # C6 PDIP28 x2 (P4, A3/B3 core)
    ['U9275','U9276','U9277','U9278'],          # C7 DIP16 L19.8 x4 (S34 输出)
    ['U9279','U9280','U9281','U9283'],          # C8 DIP16 L19.8 x4 (PSUM 输出)
]
flat = [d for col in COLS for d in col]
assert len(flat) == 26 and len(set(flat)) == 26 and set(flat) == set(U_DES)

# 每列 x 初值（不等距；P28 相邻列加大间距，末列压在 Q/R 左侧）
X0 = [375.0, 738.0, 1117.0, 1512.0, 1942.0, 2442.0, 2882.0, 3255.0]

# 每列焊盘半宽(最大)用于边界/间距自检
def padhw(des):
    c = CS[des]
    return max(abs(-(p['y']-c['y'])) for p in c['pins']) + max(pad_r(p) for p in c['pins'])
def padhl(des):
    c = CS[des]
    return max(abs(p['x']-c['x']) for p in c['pins']) + max(pad_r(p) for p in c['pins'])
PHW = {d: padhw(d) for d in U_DES}
PHL = {d: padhl(d) for d in U_DES}

# 各列 y0（顶片中心）初值：按堆叠高度贴合上边界
def init_y0(col):
    span = sum(L[d] for d in col) + 8.0*(len(col)-1)
    return round(-11.8 - PHL[col[0]] - 5.0, 1)
Y0INIT = [init_y0(c) for c in COLS]

NC = len(COLS)
NG = sum(len(c)-1 for c in COLS)
NV = NC*2 + NG
GSTART = []
_acc = 0
for c in COLS:
    GSTART.append(_acc); _acc += len(c)-1
GOFF = 2*NC

def decode(v):
    x = np.zeros(26); y = np.zeros(26); gaps = []
    for ci, col in enumerate(COLS):
        cx = v[ci]; yy = v[NC+ci]
        for k, d in enumerate(col):
            x[IDX[d]] = cx; y[IDX[d]] = yy
            if k < len(col)-1:
                gp = v[GOFF + GSTART[ci] + k]
                gaps.append(gp)
                yy -= (L[d]+L[col[k+1]])/2.0 + gp
    return x, y, gaps

TARGET = 10.5
TB = -11.8          # 上边界（pad y <= TB）
BB = -3216.55       # 下边界（pad y >= BB）
XL = 11.8; XR = 3925.2

def penalty(v, x, y, gaps):
    pen = 0.0
    # x 顺序与最小间距
    for ci in range(NC-1):
        dx = v[ci+1]-v[ci]
        if dx < 340: pen += (340-dx)**2 * 20
    # 偏离初值（弱）
    for ci in range(NC):
        pen += 0.02*(v[ci]-X0[ci])**2
    # 焊盘边界 & 本体间隙
    for ci, col in enumerate(COLS):
        for d in col:
            oi = IDX[d]
            top = y[oi]+PHL[d]; bot = y[oi]-PHL[d]
            if top > TB: pen += (top-TB)**2*30
            if bot < BB: pen += (BB-bot)**2*30
            left = x[oi]-PHW[d]; right = x[oi]+PHW[d]
            if left < XL: pen += (XL-left)**2*30
            if right > XR: pen += (right-XR)**2*30
    for gp in gaps:
        if gp < 4.5: pen += (4.5-gp)**2*100
        if gp > 12.0: pen += (gp-12.0)**2*100
    return pen

def objective(v):
    x, y, gaps = decode(v)
    r = min_gap(x, y, with_obs=True)
    g, pair, gobs = r[0], r[1], r[2]
    pen = penalty(v, x, y, gaps)
    if g < TARGET:
        pen += (TARGET-g)**2*3000
    if gobs < 6.0:
        pen += (6.0-gobs)**2*150
    return pen

def make_bounds():
    bd = []
    for ci in range(NC):
        bd.append((X0[ci]-45, X0[ci]+45))
    for ci, col in enumerate(COLS):
        y0 = Y0INIT[ci]
        bd.append((y0-120, y0+90))
    for ci, col in enumerate(COLS):
        for k in range(len(col)-1):
            bd.append((4.5, 12.0))
    return bd

if __name__ == '__main__':
    bounds = make_bounds()
    print('vars', NV, 'X0', X0, 'Y0INIT', Y0INIT)
    vinit = np.array(X0 + Y0INIT + [8.0]*NG, dtype=float)
    xi, yi, gi = decode(vinit)
    r = min_gap(xi, yi, with_obs=True)
    print('init min U-U gap=%.3f  pair=%s<->%s  TH-SMD min=%.3f pen=%.2f' % (
        r[0], U_DES[r[1][0]], U_DES[r[1][1]], r[2], penalty(vinit, xi, yi, gi)))

    t0 = time.time()
    res = differential_evolution(objective, bounds, seed=42, maxiter=260, popsize=9,
                                 tol=1e-9, mutation=(0.4,1.0), recombination=0.82,
                                 polish=True, disp=True)
    print('DE %.1fs fun=%.4f' % (time.time()-t0, res.fun))
    x, y, gaps = decode(res.x)
    r = min_gap(x, y, with_obs=True)
    print('RESULT min U-U=%.4f  %s<->%s  TH-SMD=%.3f  pen=%.3f' % (
        r[0], U_DES[r[1][0]], U_DES[r[1][1]], r[2], penalty(res.x, x, y, gaps)))

    A = {
        'x': [float(a) for a in x], 'y': [float(a) for a in y],
        'min_gap': r[0], 'thsmd_min': r[2], 'gaps': [float(g) for g in gaps],
        'cols': [[d for d in c] for c in COLS],
        'x0': [float(v) for v in res.x[:NC]],
    }
    json.dump(A, open('scratch_b092_offline/A_result.json','w',encoding='utf-8'), ensure_ascii=False, indent=1)
    for ci, col in enumerate(COLS):
        print(' C%d x=%.1f: %s' % (ci+1, res.x[ci],
            ' '.join('%s(%.1f)'%(d,y[IDX[d]]) for d in sorted(col,key=lambda d:-y[IDX[d]]))))
