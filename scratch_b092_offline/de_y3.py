#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段A终版：固定x与列内间隙，仅对8个列顶片y做全局优化（8维，易收敛）。纯离线。"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import differential_evolution
from plan_A import (COLS, NC, NG, GOFF, GSTART, IDX, decode, penalty, U_DES, min_gap,
                    PHW, PHL, TB, BB, XL, XR)
from gaplib import L, W

XC=[380.0, 754.0, 1139.0, 1535.0, 2081.0, 2613.0, 3149.0, 3523.0]

BB_D=[d for col in COLS for d in col]
BW=np.array([W[d]/2.0 for d in BB_D]); BL=np.array([L[d]/2.0 for d in BB_D])
OWN=np.array([IDX[d] for d in BB_D])
def body_overlap(x,y):
    cx=x[OWN]; cy=y[OWN]; out=[]
    for i in range(len(BB_D)):
        for j in range(i+1,len(BB_D)):
            ox=min(cx[i]+BW[i],cx[j]+BW[j])-max(cx[i]-BW[i],cx[j]-BW[j])
            oy=min(cy[i]+BL[i],cy[j]+BL[j])-max(cy[i]-BL[i],cy[j]-BL[j])
            if ox>0 and oy>0 and ox*oy>4.0:
                out.append((BB_D[i],BB_D[j],round(ox,1),round(oy,1),round(ox*oy,1)))
    return out

# 固定列内间隙（取自已知优良解）
GAPS=[5.89,8.89,7.61, 9.43,9.68,6.28, 9.2,8.16, 11.18,6.18, 8.39, 11.68, 12.0,9.86,9.44, 9.58,6.32,8.77]
assert len(GAPS)==NG

# 每列 y0 边界（保证该列所有焊盘在板内）
def y0_bounds(col):
    S=sum((L[col[k]]+L[col[k+1]])/2.0+GAPS[GSTART[ci_local]] for k,ci_local in
          [(k, sum(len(c)-1 for c in COLS[:ci])+k) for k in range(len(col)-1)])
    hi=TB-PHL[col[0]]
    lo=BB+S+PHL[col[-1]]
    return (lo,hi)
YBD=[]
for ci,col in enumerate(COLS):
    S=sum((L[col[k]]+L[col[k+1]])/2.0+GAPS[GSTART[ci]+k] for k in range(len(col)-1))
    hi=TB-PHL[col[0]]; lo=BB+S+PHL[col[-1]]
    YBD.append((lo,hi))
print('XC',XC)
print('y0 bounds',[tuple(round(z,1) for z in b) for b in YBD])

def full_v(y0s):
    return np.array(list(XC)+list(y0s)+list(GAPS),dtype=float)

TARGET=10.5
def objective(y0s):
    v=full_v(y0s); x,y,gaps=decode(v)
    r=min_gap(x,y,with_obs=True); g,gobs=r[0],r[2]
    pen=penalty(v,x,y,gaps)
    if g<TARGET: pen+=(TARGET-g)**2*8000
    if gobs<7.0: pen+=(7.0-gobs)**2*500
    bo=body_overlap(x,y); pen+=sum(o[4] for o in bo)*5000
    return pen

# 种子 y0：贴合上边界
seed=np.array([b[1]-1.0 for b in YBD],dtype=float)
v=full_v(seed); x,y,_=decode(v); r=min_gap(x,y,with_obs=True)
print('seed UU=%.3f TH-SMD=%.3f body=%d out=%d' % (r[0],r[2],len(body_overlap(x,y)),
    sum(1 for d in U_DES if y[IDX[d]]+PHL[d]>TB or y[IDX[d]]-PHL[d]<BB or x[IDX[d]]-PHW[d]<XL or x[IDX[d]]+PHW[d]>XR)))

rng=np.random.default_rng(9)
popsize=20
init=np.array([seed]+[np.clip(seed+rng.normal(0,60,size=NC),
                             [b[0] for b in YBD],[b[1] for b in YBD]) for _ in range(popsize-1)])
t0=time.time()
res=differential_evolution(objective,YBD,seed=13,maxiter=600,popsize=popsize,
                           tol=1e-10,mutation=(0.5,1.0),recombination=0.85,
                           polish=True,disp=True,init=init)
print('DE %.1fs fun=%.3f' % (time.time()-t0,res.fun))
v=full_v(res.x); x,y,gaps=decode(v); r=min_gap(x,y,with_obs=True); bo=body_overlap(x,y)
ob=sum(1 for d in U_DES if y[IDX[d]]+PHL[d]>TB or y[IDX[d]]-PHL[d]<BB or x[IDX[d]]-PHW[d]<XL or x[IDX[d]]+PHW[d]>XR)
print('RESULT UU=%.4f %s<->%s TH-SMD=%.3f body=%d out=%d' % (
    r[0],U_DES[r[1][0]],U_DES[r[1][1]],r[2],len(bo),ob))
for p in bo[:5]:print('  ',p)
A={'x':[float(a) for a in x],'y':[float(a) for a in y],'min_gap':r[0],
   'thsmd_min':r[2],'gaps':[float(a) for a in gaps],
   'cols':[[d for d in c] for c in COLS],'x0':list(XC),
   'body_overlap_cnt':len(bo),'out_cnt':ob}
json.dump(A,open('scratch_b092_offline/A_best.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
for ci,col in enumerate(COLS):
    print(' C%d x=%.1f: %s' % (ci+1,XC[ci],
        ' '.join('%s(%.1f)'%(d,y[IDX[d]]) for d in sorted(col,key=lambda d:-y[IDX[d]]))))
