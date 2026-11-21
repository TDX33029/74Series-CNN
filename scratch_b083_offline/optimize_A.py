#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段A优化：24片U分8列，寻找同层不同net焊盘净距>=TARGET 的布局。纯离线，不碰EDA。"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import differential_evolution
from gaplib import CS, L, W, ideal_y, min_pad_gap
from fastgap import U_DES, min_gap, U_DES as ULIST

IDX = {d: i for i, d in enumerate(U_DES)}
IDEAL = ideal_y()
# 无排针网络的芯片：用强连接邻居的理想y代入（与v1一致）
IDEAL['U9063'] = IDEAL['U9064'] = -2295.0   # PDIP-28 对，与 U9065/U9066 同簇
IDEAL['U9071'] = -1258.9                    # 与 U9079 同簇

# ---- 列分配（沿用 v1 的按连接数/封装分组，列内按排针理想y重排） ----
COLS = [
    ['U9040', 'U9046', 'U9045'],                 # c1 PDIP-20 x3
    ['U9044', 'U9048', 'U9047'],                 # c2 DIP-16(L20.4) x3  (按ideal重排)
    ['U9065', 'U9066'],                          # c3 PDIP-28 x2
    ['U9072', 'U9073', 'U9079', 'U9074'],        # c4 DIP-16(L19.8) x4  (按ideal重排)
    ['U9041', 'U9042', 'U9043'],                 # c5 DIP-16(L20.4) x3
    ['U9063', 'U9064'],                          # c6 PDIP-28 x2
    ['U9038', 'U9039', 'U9037'],                 # c7 PDIP-20 x3  (按ideal重排)
    ['U9186', 'U9050', 'U9049', 'U9071'],        # c8 窄体 x4  (按ideal重排)
]
flat = [d for col in COLS for d in col]
assert len(flat) == 24 and len(set(flat)) == 24 and set(flat) == set(U_DES)

V1X = [375.0, 758.2, 1138.3, 1532.0, 1968.8, 2348.9, 2890.0, 3267.0]
TOP_LIMIT = -11.8
BOT_LIMIT = -3216.2
TARGET = 10.5  # 优化目标（高于10留余量）

# ---- 变量布局: [x0..x7, y0_0..y0_7, gap_{c,k}] ----
NC = len(COLS)
NG = sum(len(c) - 1 for c in COLS)
NV = NC * 2 + NG

x_idx = list(range(NC))
y0_idx = list(range(NC, 2 * NC))
g_off = 2 * NC
g_idx = []
p = g_off
for c in COLS:
    for k in range(len(c) - 1):
        g_idx.append(p); p += 1


def decode(v):
    xs = v[x_idx]
    x = np.zeros(24)
    y = np.zeros(24)
    for ci, col in enumerate(COLS):
        y0 = v[y0_idx[ci]]
        xs_ci = xs[ci]
        for k, d in enumerate(col):
            oi = IDX[d]
            x[oi] = xs_ci
            if k == 0:
                y[oi] = y0
            else:
                prev = col[k-1]
                gp = v[g_idx[g_off - g_off + 0]] if False else None
        # 重算列内 y（顺序累加）
        yy = y0
        for k, d in enumerate(col):
            oi = IDX[d]
            y[oi] = yy
            if k < len(col) - 1:
                nx = col[k+1]
                yy = yy - (L[d] + L[nx]) / 2.0 - v[g_idx[g_off + 0]] if False else yy
        # 用正确的 gap 索引
        gi = 0
        yy = y0
        for k, d in enumerate(col):
            y[IDX[d]] = yy
            if k < len(col) - 1:
                gpos = g_idx[g_off - g_off + sum(len(cc)-1 for cc in COLS[:ci]) + k]
                yy = yy - (L[d] + L[col[k+1]]) / 2.0 - gpos
    return x, y


# 简洁正确的 decode2
GSTART = []
_acc = 0
for c in COLS:
    GSTART.append(_acc); _acc += len(c) - 1

def decode2(v):
    x = np.zeros(24); y = np.zeros(24); gaps = []
    for ci, col in enumerate(COLS):
        cx = v[ci]; y0 = v[NC + ci]
        yy = y0
        for k, d in enumerate(col):
            oi = IDX[d]
            x[oi] = cx; y[oi] = yy
            if k < len(col) - 1:
                gp = v[g_off + GSTART[ci] + k]
                gaps.append(gp)
                yy = yy - (L[d] + L[col[k+1]]) / 2.0 - gp
    return x, y, gaps


def penalty(v):
    pen = 0.0
    # 列 x 边界
    for ci in range(NC):
        x = v[ci]
        lo = 372 if ci == 0 else V1X[ci] - 55
        hi = 3370 if ci == NC - 1 else V1X[ci] + 55
        if x < lo: pen += (lo - x) ** 2 * 50
        if x > hi: pen += (x - hi) ** 2 * 50
    # 顺序约束 x 递增
    for ci in range(NC - 1):
        if v[ci+1] - v[ci] < 345:
            pen += (345 - (v[ci+1] - v[ci])) ** 2 * 50
    # 本体上下边界 & y0 合理
    x, y, gaps = decode2(v)
    for d in U_DES:
        oi = IDX[d]
        top = y[oi] + L[d] / 2.0
        bot = y[oi] - L[d] / 2.0
        if top > TOP_LIMIT: pen += (top - TOP_LIMIT) ** 2 * 50
        if bot < BOT_LIMIT: pen += (BOT_LIMIT - bot) ** 2 * 50
    # gap 范围 [4.5, 13]，偏好 8~12
    for gp in gaps:
        if gp < 4.5: pen += (4.5 - gp) ** 2 * 200
        if gp > 13: pen += (gp - 13) ** 2 * 200
    # 偏离理想 y 惩罚（弱）
    for d in U_DES:
        oi = IDX[d]
        if IDEAL.get(d) is not None:
            pen += 0.0008 * (y[oi] - IDEAL[d]) ** 2
    # 偏离 v1 x 惩罚（弱，限制移动量）
    for ci in range(NC):
        pen += 0.02 * (v[ci] - V1X[ci]) ** 2
    return pen


def objective(v):
    x, y, gaps = decode2(v)
    g, pair, _ = min_gap(x, y)
    # 主目标：最大化 min gap（用 TARGET 为拐点的软惩罚）
    pen = penalty(v)
    if g >= TARGET:
        return pen + 0.05 * (TARGET - g) ** 2 + 0.001 * np.sum((y - y) ** 2)
    return pen + (TARGET - g) ** 2 * 1000


def make_bounds():
    bd = []
    for ci in range(NC):
        lo = 372 if ci == 0 else V1X[ci] - 50
        hi = 3400 if ci == NC - 1 else V1X[ci] + 50
        bd.append((lo, hi))
    for ci, col in enumerate(COLS):
        # y0 初始用 v1 顶片 y ± 70
        v1top = v1_top[ci]
        bd.append((v1top - 90, v1top + 90))
    for ci, col in enumerate(COLS):
        for k in range(len(col)-1):
            bd.append((4.5, 13.0))
    return bd

# v1 顶片 y
v1 = json.load(open('tools/B08_batch/plans/B08-3_FC1/layout.json', encoding='utf-8'))
v1_top = []
for col in COLS:
    v1_top.append(max(v1[d]['y'] for d in col))

bounds = make_bounds()
print('vars', NV, 'bounds', bounds)
print('初始(v1参数) gap:')
x0, y0, g0 = decode2(np.array([b[0] for b in bounds]))
# 用真实 v1 参数评估
vinit = np.array([V1X[ci] for ci in range(NC)] + [v1_top[ci] for ci in range(NC)] + [9.0]*NG)
xi, yi, gi_ = decode2(vinit)
gg, pp, _ = min_gap(xi, yi)
print('  vinit gap=%.3f pen=%.2f' % (gg, penalty(vinit)))

t0 = time.time()
res = differential_evolution(objective, bounds, seed=42, maxiter=600, popsize=12,
                             tol=1e-9, mutation=(0.4, 1.0), recombination=0.8,
                             polish=True, disp=True)
print('DE done in %.1fs, fun=%.5f' % (time.time()-t0, res.fun))
x, y, gaps = decode2(res.x)
g, pair, allgaps = min_gap(x, y)
print('RESULT min gap=%.4f  %s <-> %s' % (g, U_DES[pair[0]], U_DES[pair[1]]))
print('pen=%.4f' % penalty(res.x))
out = {'x': [float(a) for a in x], 'y': [float(a) for a in y], 'gaps': [float(a) for a in gaps],
       'min_gap': g, 'cols': COLS}
json.dump(out, open('scratch_b083_offline/A_result.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
for ci, col in enumerate(COLS):
    print(' c%d x=%.1f: %s' % (ci+1, res.x[ci], ' '.join('%s(%.1f)' % (d, y[IDX[d]]) for d in col)))
