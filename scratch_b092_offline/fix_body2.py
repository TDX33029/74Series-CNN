#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段A修正v2：仅平移问题列x消除跨列本体重叠，再在x固定下重优化y恢复焊盘净距。纯离线。"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import minimize
from plan_A import (COLS, NC, NG, GOFF, GSTART, IDX, decode, penalty, U_DES, min_gap)
from gaplib import L, W

A = json.load(open('scratch_b092_offline/A_final.json', encoding='utf-8'))

def vec_from(xx, yy, cols=COLS):
    v = list(xx)
    for ci, col in enumerate(cols):
        v.append(max(yy[IDX[d]] for d in col))
    for ci, col in enumerate(cols):
        ys = sorted([yy[IDX[d]] for d in col], reverse=True)
        for k in range(len(col)-1):
            v.append(ys[k]-ys[k+1]-(L[col[k]]+L[col[k+1]])/2.0)
    return np.array(v, dtype=float)

xx0 = list(A['x0']); yy0 = list(A['y'])
v0 = vec_from(xx0, yy0)
print('x0(cols)=', [round(v,1) for v in xx0])
print('y0(cols)=', [round(v0[NC+ci],1) for ci in range(NC)])
print('gaps=', [round(v0[GOFF+i],2) for i in range(NG)])

# 目标 x：仅平移 C4 与 C6（保持 C8 不动以免靠近 Q/R）
xx = [375.5, 739.6, 1118.7, 1522.7, 1921.2, 2456.6, 2853.3, 3258.3]
# 用解码后的 x 覆盖（只改列 x，y 沿用）
def decode_xy(xcol, yvec):
    x = np.zeros(26); y = np.zeros(26)
    for ci, col in enumerate(COLS):
        yy = yvec[NC+ci]
        for k, d in enumerate(col):
            x[IDX[d]] = xcol[ci]; y[IDX[d]] = yy
            if k < len(col)-1:
                yy -= (L[d]+L[col[k+1]])/2.0 + yvec[GOFF+GSTART[ci]+k]
    return x, y

BB_D = [d for col in COLS for d in col]
BW = np.array([W[d]/2.0 for d in BB_D]); BL = np.array([L[d]/2.0 for d in BB_D])
OWN = np.array([IDX[d] for d in BB_D])
def body_overlap(x, y):
    cx=x[OWN]; cy=y[OWN]; tot=0.0; cnt=0
    for i in range(len(BB_D)):
        for j in range(i+1,len(BB_D)):
            ox=min(cx[i]+BW[i],cx[j]+BW[j])-max(cx[i]-BW[i],cx[j]-BW[j])
            oy=min(cy[i]+BL[i],cy[j]+BL[j])-max(cy[i]-BL[i],cy[j]-BL[j])
            if ox>0 and oy>0 and ox*oy>0:
                tot+=ox*oy; cnt+=1
    return tot,cnt

print('before x-shift body:', body_overlap(*decode_xy(xx0, v0)))
print('after  x-shift body:', body_overlap(*decode_xy(xx,  v0)))

# y-only 优化变量：从 v0 中取 y0 + gaps
yidx = list(range(NC, len(v0)))
yvec0 = v0[yidx].copy()

def full_vec(yvec):
    v = np.array(xx + list(yvec), dtype=float)
    return v

def objective(yvec, target):
    v = full_vec(yvec)
    x, y, gaps_v = decode(v)
    r = min_gap(x, y, with_obs=True)
    g, gobs = r[0], r[2]
    pen = penalty(v, x, y, gaps_v)
    if g < target: pen += (target-g)**2*5000
    if gobs < 8.0: pen += (8.0-gobs)**2*300
    bo,bcnt = body_overlap(x,y)
    pen += bo*2000.0
    return pen

best = yvec0.copy()
for target in [10.6, 10.8, 11.0]:
    bd = []
    for k in yidx:
        if k >= GOFF:
            lo = max(4.5, best[k-NC]-6.0)
            hi = max(lo+0.5, min(12.0, best[k-NC]+6.0))
        else:
            lo = best[k-NC]-60.0; hi = best[k-NC]+60.0
        bd.append((lo,hi))
    t0=time.time()
    res = minimize(objective, best, args=(target,), method='L-BFGS-B', bounds=bd,
                   options={'maxiter':1200,'ftol':1e-13,'gtol':1e-9})
    v=full_vec(res.x); x,y,gv=decode(v); r=min_gap(x,y,with_obs=True); bo,bcnt=body_overlap(x,y)
    print('target %.2f -> UU=%.4f %s<->%s thsmd=%.3f body=%d/%.3f pen=%.2f (%.1fs)' % (
        target,r[0],U_DES[r[1][0]],U_DES[r[1][1]],r[2],bcnt,bo,penalty(v,x,y,gv),time.time()-t0))
    if r[0]>=10.0 and bcnt==0 and r[2]>5.0:
        best=res.x.copy()
    else:
        print('  keep prev'); break

v=full_vec(best); x,y,gv=decode(v); r=min_gap(x,y,with_obs=True); bo,bcnt=body_overlap(x,y)
print('FINAL UU=%.4f TH-SMD=%.3f body=%d/%.4f' % (r[0],r[2],bcnt,bo))
A2=dict(A)
A2.update({'x':[float(a) for a in x],'y':[float(a) for a in y],
           'min_gap':r[0],'thsmd_min':r[2],'gaps':[float(g) for g in gv],
           'x0':list(xx),'body_overlap_cnt':bcnt,'body_overlap_area':float(bo)})
json.dump(A2, open('scratch_b092_offline/A_final.json','w',encoding='utf-8'), ensure_ascii=False, indent=1)
for ci,col in enumerate(COLS):
    print(' C%d x=%.1f: %s' % (ci+1,xx[ci],
        ' '.join('%s(%.1f)'%(d,y[IDX[d]]) for d in sorted(col,key=lambda d:-y[IDX[d]]))))
