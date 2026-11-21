#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段A：逐片U的y坐标坐标下降（5mil步长），最大化同层U-U最小焊盘净距。纯离线。"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from plan_A import (COLS, NC, NG, IDX, decode, U_DES, min_gap, PHW, PHL, TB, BB, XL, XR)
from gaplib import L, W

XC=[375.5, 739.6, 1118.7, 1538.7, 1935.2, 2480.6, 2875.3, 3280.3]
BB_D=[d for col in COLS for d in col]
BW=np.array([W[d]/2.0 for d in BB_D]); BL=np.array([L[d]/2.0 for d in BB_D])
OWN=np.array([IDX[d] for d in BB_D])
def body_overlap(y):
    cy=y[OWN]; cx=np.array([XC[[ci for ci,col in enumerate(COLS) if d in col][0]] for d in BB_D])
    out=[]
    for i in range(len(BB_D)):
        for j in range(i+1,len(BB_D)):
            ox=min(cx[i]+BW[i],cx[j]+BW[j])-max(cx[i]-BW[i],cx[j]-BW[j])
            oy=min(cy[i]+BL[i],cy[j]+BL[j])-max(cy[i]-BL[i],cy[j]-BL[j])
            if ox>0 and oy>0 and ox*oy>4.0: out.append((BB_D[i],BB_D[j]))
    return out

A=json.load(open('scratch_b092_offline/A_best.json',encoding='utf-8'))
y=np.array(A['y'],dtype=float)
x=np.array([XC[[ci for ci,col in enumerate(COLS) if d in col][0]] for d in U_DES],dtype=float)

def evaluate(yy):
    r=min_gap(x,yy,with_obs=True)
    bo=body_overlap(yy)
    ob=sum(1 for i,d in enumerate(U_DES) if yy[i]+PHL[d]>TB or yy[i]-PHL[d]<BB or x[i]-PHW[d]<XL or x[i]+PHW[d]>XR)
    ok=(len(bo)==0 and ob==0 and r[2]>2.0)
    return r[0],r[2],ok

g,go,ok=evaluate(y)
print('start UU=%.4f TH=%.2f ok=%s'%(g,go,ok))

# 逐片候选范围（受同列邻居+板框约束）
ranges={}
for ci,col in enumerate(COLS):
    idxs=[IDX[d] for d in col]
    for p,i in enumerate(idxs):
        d=U_DES[i]
        lo=BB+PHL[d]; hi=TB-PHL[d]
        if p>0:
            prev=col[p-1]; lo=max(lo, y[IDX[prev]]+(L[prev]+L[d])/2.0+4.5)
        if p<len(col)-1:
            nxt=col[p+1]; hi=min(hi, y[IDX[nxt]]-(L[d]+L[nxt])/2.0-4.5)
        ranges[i]=(lo,hi)

bestscore=g
t0=time.time()
for sweep in range(8):
    improved=False
    idx_order=list(range(26))
    if sweep%2: idx_order=idx_order[::-1]
    for i in idx_order:
        lo,hi=ranges[i]
        # 以5mil扫描（围绕当前值 ±120）
        c0=max(lo,y[i]-120); c1=min(hi,y[i]+120)
        cands=np.arange(c0,c1+0.1,5.0)
        loc=(-1e18,None,None)
        for yy in cands:
            trial=y.copy(); trial[i]=yy
            gg,ggo,ok=evaluate(trial)
            if not ok: continue
            score=gg
            if score>loc[0]: loc=(score,yy,ggo)
        if loc[1] is not None and loc[0]>bestscore+1e-4:
            y[i]=loc[1]; bestscore=loc[0]; improved=True
            # 更新邻居范围
            ci=[ci for ci,col in enumerate(COLS) if U_DES[i] in col][0]
            col=COLS[ci]; p=col.index(U_DES[i])
            # 重新计算整列范围
            for pp,dd in enumerate(col):
                ii=IDX[dd]; l=BB+PHL[dd]; h=TB-PHL[dd]
                if pp>0: l=max(l,y[IDX[col[pp-1]]]+(L[col[pp-1]]+L[dd])/2.0+4.5)
                if pp<len(col)-1: h=min(h,y[IDX[col[pp+1]]]-(L[dd]+L[col[pp+1]])/2.0-4.5)
                ranges[ii]=(l,h)
    g,go,ok=evaluate(y)
    print(' sweep%d UU=%.4f TH=%.2f (%.1fs)'%(sweep+1,g,go,time.time()-t0))
    if not improved: break

r=min_gap(x,y,with_obs=True); bo=body_overlap(y)
ob=sum(1 for i,d in enumerate(U_DES) if y[i]+PHL[d]>TB or y[i]-PHL[d]<BB or x[i]-PHW[d]<XL or x[i]+PHW[d]>XR)
print('FINAL UU=%.4f %s<->%s TH=%.3f body=%d out=%d'%(r[0],U_DES[r[1][0]],U_DES[r[1][1]],r[2],len(bo),ob))
A['x']=[float(a) for a in x]; A['y']=[float(a) for a in y]
A['min_gap']=r[0]; A['thsmd_min']=r[2]; A['body_overlap_cnt']=len(bo); A['out_cnt']=ob
A['x0']=list(XC)
json.dump(A,open('scratch_b092_offline/A_best.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
for ci,col in enumerate(COLS):
    print(' C%d x=%.1f: %s'%(ci+1,XC[ci],' '.join('%s(%.1f)'%(d,y[IDX[d]]) for d in sorted(col,key=lambda d:-y[IDX[d]]))))
