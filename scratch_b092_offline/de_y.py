#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段A：固定理论安全列x，用全局优化搜索y(顶片y+列内间隙)，满足焊盘净距/越界/TH-SMD。纯离线。"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import differential_evolution
from plan_A import (COLS, NC, NG, GOFF, GSTART, IDX, decode, penalty, U_DES, min_gap,
                    PHW, PHL, TB, BB, XL, XR)
from gaplib import L, W

# 理论最小安全列 x：C5-C6=P28对532; C4-C5/C6-C7 需 >=534; 其余按本体+焊盘
XC=[196.0, 551.0, 923.0, 1307.0, 1852.0, 2384.0, 2918.0, 3291.0]

def make_v(yv):
    return np.array(list(XC)+list(yv), dtype=float)

# 本体 bbox（x 固定，验证零重叠）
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

# y0 边界
def y0_bounds(col):
    S=sum((L[col[k]]+L[col[k+1]])/2.0+8.0 for k in range(len(col)-1))
    hi=TB-PHL[col[0]]
    lo=BB+S+PHL[col[-1]]
    if lo>hi-5: lo=hi-15.0
    return (lo,hi)

bd=[]
for col in COLS: bd.append(y0_bounds(col))
for col in COLS:
    for k in range(len(col)-1): bd.append((4.5,12.0))
print('XC',XC)
print('y0 bounds',[tuple(round(z,1) for z in b) for b in bd[:NC]])

TARGET=10.5
def objective(yv):
    v=make_v(yv); x,y,gaps=decode(v)
    r=min_gap(x,y,with_obs=True); g,gobs=r[0],r[2]
    pen=penalty(v,x,y,gaps)
    if g<TARGET: pen+=(TARGET-g)**2*6000
    if gobs<7.0: pen+=(7.0-gobs)**2*400
    bo=body_overlap(x,y); pen+=sum(o[4] for o in bo)*3000.0
    return pen

# 初值
yv0=[]
for col in COLS: yv0.append(y0_bounds(col)[1]-1.0)
yv0 += [8.0]*NG
yv0=np.array(yv0,dtype=float)
x,y,_=decode(make_v(yv0)); r=min_gap(x,y,with_obs=True)
print('init UU=%.3f TH-SMD=%.3f body=%d out=%d obj=%.1f' % (
    r[0],r[2],len(body_overlap(x,y)),
    sum(1 for d in U_DES if y[IDX[d]]+PHL[d]>TB or y[IDX[d]]-PHL[d]<BB or x[IDX[d]]-PHW[d]<XL or x[IDX[d]]+PHW[d]>XR),
    objective(yv0)))

t0=time.time()
res=differential_evolution(objective,bd,seed=11,maxiter=260,popsize=10,
                           tol=1e-9,mutation=(0.4,1.0),recombination=0.8,
                           polish=False,disp=True,init='sobol')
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
json.dump(A,open('scratch_b092_offline/A_dey.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
for ci,col in enumerate(COLS):
    print(' C%d x=%.1f: %s' % (ci+1,XC[ci],
        ' '.join('%s(%.1f)'%(d,y[IDX[d]]) for d in sorted(col,key=lambda d:-y[IDX[d]]))))
