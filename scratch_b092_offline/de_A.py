#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段A全约束全局优化：焊盘净距>=10.5 + 本体零重叠 + 越界 + TH-SMD。纯离线。"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import differential_evolution
from plan_A import (COLS, NC, NG, GOFF, IDX, decode, penalty, U_DES, min_gap,
                    PHW, PHL, TB, BB, XL, XR)
from gaplib import L, W

# 本体 bbox
BB_D=[d for col in COLS for d in col]
BW=np.array([W[d]/2.0 for d in BB_D]); BL=np.array([L[d]/2.0 for d in BB_D])
OWN=np.array([IDX[d] for d in BB_D])

def body_area(x,y):
    cx=x[OWN]; cy=y[OWN]; tot=0.0; cnt=0
    for i in range(len(BB_D)):
        for j in range(i+1,len(BB_D)):
            ox=min(cx[i]+BW[i],cx[j]+BW[j])-max(cx[i]-BW[i],cx[j]-BW[j])
            oy=min(cy[i]+BL[i],cy[j]+BL[j])-max(cy[i]-BL[i],cy[j]-BL[j])
            if ox>0 and oy>0 and ox*oy>4.0:
                tot+=ox*oy; cnt+=1
    return tot,cnt

TARGET=10.5

def objective(v):
    x,y,gaps=decode(v)
    r=min_gap(x,y,with_obs=True)
    g,gobs=r[0],r[2]
    pen=penalty(v,x,y,gaps)
    if g<TARGET: pen+=(TARGET-g)**2*5000
    if gobs<8.0: pen+=(8.0-gobs)**2*300
    ba,bc=body_area(x,y)
    pen+=ba*12.0
    return pen

# y0 上界/下界按列堆叠高度
def y0_bounds(col):
    span=sum(L[d] for d in col)+12.0*(len(col)-1)
    hi=TB-PHL[col[0]]-2.0
    lo=BB+PHL[col[-1]]+span
    return (max(lo,hi-900),hi)

bounds=[]
# x: C1..C8，允许 C1 很小、C8 不超过 Q/R
XB=[(188.0,300.0),(580.0,780.0),(950.0,1200.0),(1300.0,1580.0),
    (1750.0,2050.0),(2300.0,2620.0),(2750.0,3060.0),(3200.0,3315.0)]
for b in XB: bounds.append(b)
for col in COLS:
    lo,hi=y0_bounds(col); bounds.append((lo,hi))
for col in COLS:
    for k in range(len(col)-1):
        bounds.append((4.5,12.0))

print('bounds x:',XB)
print('y0 bounds:',[y0_bounds(c) for c in COLS])

# 初始猜测（原 11.3 解的 y + 理论 x）
old=json.load(open('scratch_b092_offline/A_result.json',encoding='utf-8'))
init=[]
for ci in range(NC): init.append(XB[ci][1]-40)
oldy=old['y']
for ci,col in enumerate(COLS):
    init.append(max(oldy[IDX[d]] for d in col))
for ci,col in enumerate(COLS):
    ys=sorted([oldy[IDX[d]] for d in col],reverse=True)
    gl=L
    for k in range(len(col)-1):
        init.append(ys[k]-ys[k+1]-(gl[col[k]]+gl[col[k+1]])/2.0)
init=np.array(init,dtype=float)
# clamp into bounds
for i,b in enumerate(bounds):
    init[i]=min(max(init[i],b[0]),b[1])
x,y,g=decode(init); r=min_gap(x,y,with_obs=True); ba,bc=body_area(x,y)
print('init UU=%.3f TH-SMD=%.3f body=%d/%.1f obj=%.1f' % (r[0],r[2],bc,ba,objective(init)))

t0=time.time()
res=differential_evolution(objective,bounds,seed=7,maxiter=400,popsize=11,
                           tol=1e-9,mutation=(0.4,1.0),recombination=0.82,
                           polish=False,disp=True,init='sobol')
print('DE %.1fs fun=%.3f' % (time.time()-t0,res.fun))
x,y,gaps=decode(res.x); r=min_gap(x,y,with_obs=True); ba,bc=body_area(x,y)
ob=sum(1 for d in U_DES if y[IDX[d]]+PHL[d]>TB or y[IDX[d]]-PHL[d]<BB or x[IDX[d]]-PHW[d]<XL or x[IDX[d]]+PHW[d]>XR)
print('RESULT UU=%.4f %s<->%s TH-SMD=%.3f body=%d/%.2f out=%d' % (
    r[0],U_DES[r[1][0]],U_DES[r[1][1]],r[2],bc,ba,ob))
A={'x':[float(a) for a in x],'y':[float(a) for a in y],'min_gap':r[0],
   'thsmd_min':r[2],'gaps':[float(a) for a in gaps],
   'cols':[[d for d in c] for c in COLS],'x0':[float(a) for a in res.x[:NC]],
   'body_overlap_cnt':bc,'body_overlap_area':float(ba),'out_cnt':ob}
json.dump(A,open('scratch_b092_offline/A_de.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
for ci,col in enumerate(COLS):
    print(' C%d x=%.1f: %s' % (ci+1,res.x[ci],
        ' '.join('%s(%.1f)'%(d,y[IDX[d]]) for d in sorted(col,key=lambda d:-y[IDX[d]]))))
