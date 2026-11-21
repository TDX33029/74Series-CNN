#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段A终版：坐标下降逐列微调顶片y（步长2mil），最大化同层U-U焊盘净距。纯离线。"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from plan_A import (COLS, NC, NG, GOFF, GSTART, IDX, decode, penalty, U_DES, min_gap,
                    PHW, PHL, TB, BB, XL, XR)
from gaplib import L, W

XC=[375.5, 739.6, 1118.7, 1538.7, 1935.2, 2480.6, 2875.3, 3280.3]
GAPS=[5.89,8.89,7.61, 9.43,9.68,6.28, 9.2,8.16, 11.18,6.18, 8.39, 11.68, 12.0,9.86,9.44, 9.58,6.32,8.77]

BB_D=[d for col in COLS for d in col]
BW=np.array([W[d]/2.0 for d in BB_D]); BL=np.array([L[d]/2.0 for d in BB_D])
OWN=np.array([IDX[d] for d in BB_D])
def body_overlap(x,y):
    cx=x[OWN]; cy=y[OWN]; out=[]
    for i in range(len(BB_D)):
        for j in range(i+1,len(BB_D)):
            ox=min(cx[i]+BW[i],cx[j]+BW[j])-max(cx[i]-BW[i],cx[j]-BW[j])
            oy=min(cy[i]+BL[i],cy[j]+BL[j])-max(cy[i]-BL[i],cy[j]-BL[j])
            if ox>0 and oy>0 and ox*oy>4.0: out.append((BB_D[i],BB_D[j],round(ox,1),round(oy,1)))
    return out

def full_v(y0s): return np.array(list(XC)+list(y0s)+list(GAPS),dtype=float)

def eval_y(y0s):
    v=full_v(y0s); x,y,gaps=decode(v)
    r=min_gap(x,y,with_obs=True); g,gobs=r[0],r[2]
    bo=body_overlap(x,y)
    ob=sum(1 for d in U_DES if y[IDX[d]]+PHL[d]>TB or y[IDX[d]]-PHL[d]<BB or x[IDX[d]]-PHW[d]<XL or x[IDX[d]]+PHW[d]>XR)
    ok=(len(bo)==0 and ob==0 and gobs>2.0)
    return g,gobs,ok,r,bo,ob

# y0 边界
YBD=[]
for ci,col in enumerate(COLS):
    S=sum((L[col[k]]+L[col[k+1]])/2.0+GAPS[GSTART[ci]+k] for k in range(len(col)-1))
    hi=TB-PHL[col[0]]; lo=BB+S+PHL[col[-1]]
    YBD.append((lo,hi))
print('YBD',[tuple(round(z,1) for z in b) for b in YBD])

# 初值：取 A_best / A_result
try:
    a=json.load(open('scratch_b092_offline/A_best.json',encoding='utf-8'))
    y0s=np.array([max(a['y'][IDX[d]] for d in col) for col in COLS],dtype=float)
except Exception:
    y0s=np.array([b[1]-2 for b in YBD],dtype=float)

g,gobs,ok,r,bo,ob=eval_y(y0s)
print('start UU=%.4f TH-SMD=%.3f body=%d out=%d' % (g,gobs,len(bo),ob))

bestscore=(-1e18,None)
t0=time.time()
for pass_ in range(6):
    improved=False
    order=list(range(NC))
    if pass_%2: order=order[::-1]
    for ci in order:
        lo,hi=YBD[ci]
        # 在允许范围内以2mil扫描
        cands=np.arange(max(lo,y0s[ci]-160), min(hi,y0s[ci]+160)+0.1, 2.0)
        localbest=(-1e18,None,None)
        for yy in cands:
            trial=y0s.copy(); trial[ci]=yy
            g,go,ok,r,bo,ob=eval_y(trial)
            if not ok: continue
            # 目标: 最大化min g；TH-SMD作次要（>6即可）
            score=g + min(go,20.0)*0.01
            if score>localbest[0]: localbest=(score,yy,g)
        if localbest[1] is not None and localbest[0]>bestscore[0]+1e-6:
            y0s[ci]=localbest[1]
            g,go,ok,r,bo,ob=eval_y(y0s)
            print(' pass%d C%d y0=%.1f -> UU=%.4f TH-SMD=%.2f' % (pass_+1,ci+1,y0s[ci],g,go))
            improved=True
            bestscore=(localbest[0],y0s.copy())
    if not improved: break

v=full_v(y0s); x,y,gaps=decode(v); r=min_gap(x,y,with_obs=True); bo=body_overlap(x,y)
ob=sum(1 for d in U_DES if y[IDX[d]]+PHL[d]>TB or y[IDX[d]]-PHL[d]<BB or x[IDX[d]]-PHW[d]<XL or x[IDX[d]]+PHW[d]>XR)
print('FINAL %.1fs UU=%.4f %s<->%s TH-SMD=%.3f body=%d out=%d' % (
    time.time()-t0,r[0],U_DES[r[1][0]],U_DES[r[1][1]],r[2],len(bo),ob))
A={'x':[float(a) for a in x],'y':[float(a) for a in y],'min_gap':r[0],
   'thsmd_min':r[2],'gaps':[float(a) for a in gaps],
   'cols':[[d for d in c] for c in COLS],'x0':list(XC),
   'body_overlap_cnt':len(bo),'out_cnt':ob}
json.dump(A,open('scratch_b092_offline/A_best.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
for ci,col in enumerate(COLS):
    print(' C%d x=%.1f: %s' % (ci+1,XC[ci],
        ' '.join('%s(%.1f)'%(d,y[IDX[d]]) for d in sorted(col,key=lambda d:-y[IDX[d]]))))
