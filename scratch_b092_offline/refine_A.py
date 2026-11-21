#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段A局部精修：从 A_result 出发把同层 U-U 最小焊盘净距推到 >=11mil。纯离线。"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import minimize
from plan_A import (COLS, NC, NG, GOFF, GSTART, IDX, decode, penalty,
                    X0, U_DES, min_gap)

A = json.load(open('scratch_b092_offline/A_result.json', encoding='utf-8'))
# 还原变量向量
v0 = []
for ci in range(NC):
    v0.append(A['x0'][ci])
for ci, col in enumerate(COLS):
    # 顶片 y（列内按 y 最大者）
    v0.append(max(A['y'][IDX[d]] for d in col))
for ci, col in enumerate(COLS):
    ys = sorted([A['y'][IDX[d]] for d in col], reverse=True)
    for k in range(len(col)-1):
        gl = __import__('gaplib').L
        v0.append(ys[k]-ys[k+1] - (gl[col[k]]+gl[col[k+1]])/2.0)
v0 = np.array(v0, dtype=float)
print('v0 len', len(v0), 'expected', NC*2+NG)

cur = A['min_gap']

def objective(v, target):
    x, y, gaps = decode(v)
    r = min_gap(x, y, with_obs=True)
    g, gobs = r[0], r[2]
    pen = penalty(v, x, y, gaps)
    if g < target:
        pen += (target-g)**2*4000
    if gobs < 6.5:
        pen += (6.5-gobs)**2*200
    return pen

# 逐档抬高目标
best = v0.copy()
for target in [10.7, 10.9, 11.1, 11.3]:
    bd = []
    for ci in range(NC):
        bd.append((best[ci]-35, best[ci]+35))
    for ci in range(NC):
        bd.append((best[NC+ci]-50, best[NC+ci]+50))
    for k in range(GOFF, len(best)):
        bd.append((max(4.5,best[k]-3.0), min(12.0,best[k]+3.0)))
    t0=time.time()
    res = minimize(objective, best, args=(target,), method='L-BFGS-B', bounds=bd,
                   options={'maxiter':600,'ftol':1e-12,'gtol':1e-8})
    x,y,gaps = decode(res.x)
    r = min_gap(x,y,with_obs=True)
    print('target %.2f -> min=%.4f %s<->%s thsmd=%.3f pen=%.3f (%.1fs)' % (
        target, r[0], U_DES[r[1][0]], U_DES[r[1][1]], r[2],
        penalty(res.x,x,y,gaps), time.time()-t0))
    if r[0] >= target-0.05 and r[2] > 5.0:
        best = res.x.copy()
    else:
        print('  keep previous best'); break

x,y,gaps = decode(best)
r = min_gap(x,y,with_obs=True)
print('FINAL min U-U=%.4f %s<->%s TH-SMD=%.3f' % (r[0], U_DES[r[1][0]], U_DES[r[1][1]], r[2]))
A2 = dict(A)
A2.update({'x':[float(a) for a in x],'y':[float(a) for a in y],
           'min_gap':r[0],'thsmd_min':r[2],'gaps':[float(g) for g in gaps],
           'x0':[float(v) for v in best[:NC]]})
json.dump(A2, open('scratch_b092_offline/A_final.json','w',encoding='utf-8'), ensure_ascii=False, indent=1)
for ci,col in enumerate(COLS):
    print(' C%d x=%.1f: %s' % (ci+1,best[ci],
        ' '.join('%s(%.1f)'%(d,y[IDX[d]]) for d in sorted(col,key=lambda d:-y[IDX[d]]))))
