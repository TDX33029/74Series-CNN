#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段A终版：以已知优良解为种子，微调列x消除本体重叠后，全局搜索y。纯离线。"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import differential_evolution
from plan_A import (COLS, NC, NG, GOFF, GSTART, IDX, decode, penalty, U_DES, min_gap,
                    PHW, PHL, TB, BB, XL, XR)
from gaplib import L, W

# 已知优良解 x 基础上，仅平移 C5/C6/C7/C8 消除跨列本体重叠
XC=[375.5, 739.6, 1118.7, 1538.7, 1935.2, 2480.6, 2875.3, 3280.3]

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

old=json.load(open('scratch_b092_offline/A_result.json',encoding='utf-8'))
oldy=old['y']
yv0=[]
for ci,col in enumerate(COLS):
    yv0.append(max(oldy[IDX[d]] for d in col))
for ci,col in enumerate(COLS):
    ys=sorted([oldy[IDX[d]] for d in col],reverse=True)
    for k in range(len(col)-1):
        yv0.append(ys[k]-ys[k+1]-(L[col[k]]+L[col[k+1]])/2.0)
yv0=np.array(yv0,dtype=float)

bd=[]
for k in range(len(yv0)):
    if k<NC: bd.append((yv0[k]-120,yv0[k]+120))
    else: bd.append((max(4.5,yv0[k]-3.5),min(12.0,yv0[k]+3.5)))

def make_v(yv): return np.array(list(XC)+list(yv),dtype=float)

TARGET=10.5
def objective(yv):
    v=make_v(yv); x,y,gaps=decode(v)
    r=min_gap(x,y,with_obs=True); g,gobs=r[0],r[2]
    pen=penalty(v,x,y,gaps)
    if g<TARGET: pen+=(TARGET-g)**2*7000
    if gobs<7.0: pen+=(7.0-gobs)**2*400
    bo=body_overlap(x,y); pen+=sum(o[4] for o in bo)*4000
    return pen

x,y,_=decode(make_v(yv0)); r=min_gap(x,y,with_obs=True)
print('seed UU=%.3f TH-SMD=%.3f body=%d out=%d obj=%.1f' % (
    r[0],r[2],len(body_overlap(x,y)),
    sum(1 for d in U_DES if y[IDX[d]]+PHL[d]>TB or y[IDX[d]]-PHL[d]<BB or x[IDX[d]]-PHW[d]<XL or x[IDX[d]]+PHW[d]>XR),
    objective(yv0)))

# 初始种群：种子 + 随机扰动
rng=np.random.default_rng(3)
popsize=14
init=np.array([yv0]+[np.clip(yv0+rng.normal(0,18,size=len(yv0)),
                             [b[0] for b in bd],[b[1] for b in bd]) for _ in range(popsize-1)])
t0=time.time()
res=differential_evolution(objective,bd,seed=5,maxiter=300,popsize=popsize,
                           tol=1e-9,mutation=(0.4,1.0),recombination=0.8,
                           polish=True,disp=True,init=init)
print('DE %.1fs fun=%.3f' % (time.time()-t0,res.fun))
v=make_v(res.x); x,y,gaps=decode(v); r=min_gap(x,y,with_obs=True); bo=body_overlap(x,y)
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
