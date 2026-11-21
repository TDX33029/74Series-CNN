#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段A最终：采用本体零重叠+焊盘净距的理论安全列x，仅优化y(列内顶片y与间隙)。纯离线。"""
import sys, os, json, math, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import minimize
from plan_A import (COLS, NC, NG, GOFF, GSTART, IDX, decode, penalty, U_DES, min_gap,
                    PHW, PHL, TB, BB, XL, XR)
from gaplib import L, W

# 理论安全列 x（相邻列均满足: 本体半宽和 < dx，且焊盘水平净距 >=10mil）
XC = [190.0, 556.0, 936.0, 1332.0, 1868.0, 2400.0, 2935.0, 3309.0]

def make_v(xcol, ycol, gaps):
    v = list(xcol) + list(ycol) + list(gaps)
    return np.array(v, dtype=float)

# 初值 y：各列按堆叠高度贴合上边界
def ycol_init():
    ycs=[]
    for col in COLS:
        ycs.append(round(TB - PHL[col[0]] - 5.0, 1))
    return ycs
YC0 = ycol_init()
GP0 = [8.0]*NG

# 本体 bbox 交叉检查（x 固定）
BB_D=[d for col in COLS for d in col]
BW=np.array([W[d]/2.0 for d in BB_D]); BL=np.array([L[d]/2.0 for d in BB_D])
OWN=np.array([IDX[d] for d in BB_D])
def body_overlap(x,y):
    cx=x[OWN]; cy=y[OWN]; out=[]
    for i in range(len(BB_D)):
        for j in range(i+1,len(BB_D)):
            ox=min(cx[i]+BW[i],cx[j]+BW[j])-max(cx[i]-BW[i],cx[j]-BW[j])
            oy=min(cy[i]+BL[i],cy[j]+BL[j])-max(cy[i]-BL[i],cy[j]-BL[j])
            if ox>0 and oy>0 and ox*oy>0:
                out.append((BB_D[i],BB_D[j],round(ox,1),round(oy,1),round(ox*oy,1)))
    return out

v0=make_v(XC,YC0,GP0)
x0,y0,_=decode(v0)
print('init body:',body_overlap(x0,y0))
r0=min_gap(x0,y0,with_obs=True)
print('init UU=%.3f pair=%s<->%s TH-SMD=%.3f' % (
    r0[0],U_DES[r0[1][0]],U_DES[r0[1][1]],r0[2]))

# 变量索引: ycol = [NC,2NC), gaps=[2NC, len)
YV=list(range(NC,2*NC)); GV=list(range(2*NC,len(v0)))

def objective(vv, target):
    v = np.array(list(XC)+list(vv), dtype=float)
    x,y,gaps = decode(v)
    r = min_gap(x,y,with_obs=True)
    g,gobs = r[0],r[2]
    pen = penalty(v,x,y,gaps)
    if g < target: pen += (target-g)**2*6000
    if gobs < 7.0: pen += (7.0-gobs)**2*400
    bo=body_overlap(x,y)
    pen += sum(o[4] for o in bo)*2000.0
    return pen

# 初值用旧解的 y 形状（把旧 y 平移到新列 x 下）: 先直接用贴合值
vv = np.array(YC0+GP0, dtype=float)
# 用旧 refined 解的 y 重排（若可用）：按列内顺序映射 y 偏移
try:
    old = json.load(open('scratch_b092_offline/A_result.json', encoding='utf-8'))
    oldy = old['y']
    for ci,col in enumerate(COLS):
        ys=sorted([oldy[IDX[d]] for d in col], reverse=True)
        vv[ci]=ys[0]
        gl=__import__('gaplib').L
        for k in range(len(col)-1):
            vv[NC+GSTART[ci]+k]=ys[k]-ys[k+1]-(gl[col[k]]+gl[col[k+1]])/2.0
    print('seeded y from old solution')
except Exception as e:
    print('seed failed:',e)

best=vv.copy()
for target in [10.3,10.6,10.9,11.1]:
    bd=[]
    for k in range(len(vv)):
        if k < NC:
            bd.append((best[k]-120, best[k]+120))
        else:
            lo=max(4.5,best[k]-4.0); hi=max(lo+0.5,min(12.0,best[k]+4.0))
            bd.append((lo,hi))
    t0=time.time()
    res=minimize(objective,best,args=(target,),method='L-BFGS-B',bounds=bd,
                 options={'maxiter':1500,'ftol':1e-14,'gtol':1e-9,'eps':1e-4})
    v=np.array(list(XC)+list(res.x),dtype=float)
    x,y,gaps=decode(v); r=min_gap(x,y,with_obs=True); bo=body_overlap(x,y)
    ob=sum(1 for d in U_DES if y[IDX[d]]+PHL[d]>TB or y[IDX[d]]-PHL[d]<BB or x[IDX[d]]-PHW[d]<XL or x[IDX[d]]+PHW[d]>XR)
    print('target %.2f -> UU=%.4f %s<->%s TH-SMD=%.3f body=%d out=%d pen=%.2f (%.1fs)' % (
        target,r[0],U_DES[r[1][0]],U_DES[r[1][1]],r[2],len(bo),ob,
        penalty(v,x,y,gaps),time.time()-t0))
    if r[0]>=10.0 and len(bo)==0 and ob==0 and r[2]>0:
        best=res.x.copy()
    else:
        print('  reject'); break

v=np.array(list(XC)+list(best),dtype=float)
x,y,gaps=decode(v); r=min_gap(x,y,with_obs=True); bo=body_overlap(x,y)
print('FINAL UU=%.4f %s<->%s TH-SMD=%.3f body=%d' % (r[0],U_DES[r[1][0]],U_DES[r[1][1]],r[2],len(bo)))
for p in bo[:5]:print('  ',p)
A={'x':[float(a) for a in x],'y':[float(a) for a in y],'min_gap':r[0],
   'thsmd_min':r[2],'gaps':[float(g) for g in gaps],
   'cols':[[d for d in c] for c in COLS],'x0':list(XC),
   'body_overlap_cnt':len(bo)}
json.dump(A,open('scratch_b092_offline/A_final2.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
for ci,col in enumerate(COLS):
    print(' C%d x=%.1f: %s' % (ci+1,XC[ci],
        ' '.join('%s(%.1f)'%(d,y[IDX[d]]) for d in sorted(col,key=lambda d:-y[IDX[d]]))))
