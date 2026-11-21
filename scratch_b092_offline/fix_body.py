#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段A修正：消除跨列本体重叠，同时保持焊盘净距>=10.5mil、无越界。纯离线。"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import minimize
from plan_A import (COLS, NC, NG, GOFF, GSTART, IDX, decode, penalty, U_DES, min_gap)
from gaplib import L, W

A = json.load(open('scratch_b092_offline/A_final.json', encoding='utf-8'))

v0 = []
for ci in range(NC):
    v0.append(A['x0'][ci])
for ci, col in enumerate(COLS):
    v0.append(max(A['y'][IDX[d]] for d in col))
for ci, col in enumerate(COLS):
    ys = sorted([A['y'][IDX[d]] for d in col], reverse=True)
    for k in range(len(col)-1):
        v0.append(ys[k]-ys[k+1]-(L[col[k]]+L[col[k+1]])/2.0)
v0 = np.array(v0, dtype=float)

# 本体 bbox（rot90: w=W, h=L）
BB_D = [d for col in COLS for d in col]
BW = np.array([W[d]/2.0 for d in BB_D])
BL = np.array([L[d]/2.0 for d in BB_D])
OWN = np.array([IDX[d] for d in BB_D])

def body_overlap(x, y):
    cx = x[OWN]; cy = y[OWN]
    n = len(BB_D)
    tot = 0.0; cnt = 0
    for i in range(n):
        for j in range(i+1, n):
            ox = min(cx[i]+BW[i],cx[j]+BW[j]) - max(cx[i]-BW[i],cx[j]-BW[j])
            oy = min(cy[i]+BL[i],cy[j]+BL[j]) - max(cy[i]-BL[i],cy[j]-BL[j])
            if ox > 0 and oy > 0 and ox*oy > 0:
                tot += ox*oy; cnt += 1
    return tot, cnt

def objective(v, target):
    x, y, gaps = decode(v)
    r = min_gap(x, y, with_obs=True)
    g, gobs = r[0], r[2]
    pen = penalty(v, x, y, gaps)
    if g < target: pen += (target-g)**2*4000
    if gobs < 8.0: pen += (8.0-gobs)**2*200
    bo, bcnt = body_overlap(x, y)
    pen += bo*8000.0
    return pen

print('init body overlap:', body_overlap(decode(v0)[0], decode(v0)[1]))
best = v0.copy()
for target in [10.6, 10.8, 11.0]:
    bd = []
    for ci in range(NC):
        bd.append((best[ci]-70, best[ci]+70))
    for ci in range(NC):
        bd.append((best[NC+ci]-60, best[NC+ci]+60))
    for k in range(GOFF, len(best)):
        bd.append((max(4.5,best[k]-3.0), min(12.0,best[k]+3.0)))
    t0=time.time()
    res = minimize(objective, best, args=(target,), method='L-BFGS-B', bounds=bd,
                   options={'maxiter':900,'ftol':1e-13,'gtol':1e-9})
    x,y,gaps = decode(res.x)
    r = min_gap(x,y,with_obs=True)
    bo,bcnt = body_overlap(x,y)
    print('target %.2f -> UU=%.4f %s<->%s thsmd=%.3f bodyArea=%.3f cnt=%d pen=%.2f (%.1fs)' % (
        target, r[0], U_DES[r[1][0]], U_DES[r[1][1]], r[2], bo, bcnt,
        penalty(res.x,x,y,gaps), time.time()-t0))
    if r[0] >= 10.0 and bcnt == 0 and r[2] > 5.0:
        best = res.x.copy()
    else:
        print('  not acceptable, keep prev'); break

x,y,gaps = decode(best)
r = min_gap(x,y,with_obs=True)
bo,bcnt = body_overlap(x,y)
print('FINAL UU=%.4f TH-SMD=%.3f bodyOverlapCnt=%d area=%.4f' % (r[0],r[2],bcnt,bo))
A2 = dict(A)
A2.update({'x':[float(a) for a in x],'y':[float(a) for a in y],
           'min_gap':r[0],'thsmd_min':r[2],'gaps':[float(g) for g in gaps],
           'x0':[float(v) for v in best[:NC]],
           'body_overlap_cnt':bcnt,'body_overlap_area':bo})
json.dump(A2, open('scratch_b092_offline/A_final.json','w',encoding='utf-8'), ensure_ascii=False, indent=1)
for ci,col in enumerate(COLS):
    print(' C%d x=%.1f: %s' % (ci+1,best[ci],
        ' '.join('%s(%.1f)'%(d,y[IDX[d]]) for d in sorted(col,key=lambda d:-y[IDX[d]]))))
