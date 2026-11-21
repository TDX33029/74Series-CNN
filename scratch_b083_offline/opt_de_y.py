#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段A：x固定v1(本体零重叠)，DE搜索24片U的y微调使同层焊盘净距最大。纯离线。"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import differential_evolution
from gaplib import CS, L, W, u_pads, pad_r, ideal_y
from fastgap import U_DES, min_gap

IDX = {d: i for i, d in enumerate(U_DES)}
v1 = json.load(open('tools/B08_batch/plans/B08-3_FC1/layout_v1_failed.json', encoding='utf-8'))
X = np.array([v1[d]['x'] for d in U_DES])
BASE_Y = np.array([v1[d]['y'] for d in U_DES])
COLX = [375.0, 758.2, 1138.3, 1532.0, 1968.8, 2348.9, 2890.0, 3267.0]
COL_OF = {}
for ci, cx in enumerate(COLX):
    for d in U_DES:
        if abs(v1[d]['x'] - cx) < 1: COL_OF[d] = ci
COLS = [[d for d in U_DES if COL_OF[d] == ci] for ci in range(8)]
IDEAL = ideal_y(); IDEAL['U9063'] = IDEAL['U9064'] = -2295.0; IDEAL['U9071'] = -1258.9
smd = []
for c in CS.values():
    if c['des'] in v1 and c['des'].startswith(('Q', 'R')):
        v = v1[c['des']]; dv = v['rot'] - c['rot']
        for p in c['pins']:
            ox, oy = p['x']-c['x'], p['y']-c['y']
            rx, ry = (-oy, ox) if abs(dv) > 0.01 else (ox, oy)
            smd.append((v['x']+rx, v['y']+ry, pad_r(p)))
smd = np.array(smd)
LOC = {d: np.array([[p[0], p[1], p[2]] for p in u_pads(d, 0, 0, 90)]) for d in U_DES}

# 修复起始间隙
for col in COLS:
    ys = sorted(col, key=lambda d: -BASE_Y[IDX[d]])
    for k in range(len(ys)-1):
        a,b=ys[k],ys[k+1]
        need=max(0.0,7.5-((BASE_Y[IDX[a]]-L[a]/2)-(BASE_Y[IDX[b]]+L[b]/2)))
        if need>0:
            for d2 in ys[k+1:]: BASE_Y[IDX[d2]]-=need

def viol(y):
    p = 0.0
    for col in COLS:
        ys=sorted([(y[IDX[d]],L[d]) for d in col],reverse=True)
        ming=4.0 if len(col)>=4 else 7.0
        for k in range(len(ys)-1):
            g=(ys[k][0]-ys[k][1]/2)-(ys[k+1][0]+ys[k+1][1]/2)
            if g<ming: p+=(ming-g)**2*5
        # 板上下
        for yy,ll in ys:
            if yy+ll/2>-11.8: p+=(yy+ll/2+11.8)**2*5
            if yy-ll/2<-3216.2: p+=(-3216.2-(yy-ll/2))**2*5
    # J / THSMD
    for oi,d in enumerate(U_DES):
        pts=LOC[d]; px=pts[:,0]+X[oi]; py=pts[:,1]+y[oi]; rr=pts[:,2]
        for jx in (45,145):
            jy=-70+np.round((py+70)/100)*100
            ok=(-3170<=jy)&(jy<=-70)
            if np.any(ok&(np.hypot(px-jx,py-jy)-rr-31.5<5.5)): p+=20
        dv=np.sqrt((px[:,None]-smd[None,:,0])**2+(py[:,None]-smd[None,:,1])**2)-rr[:,None]-smd[None,:,2]
        mn=float(dv.min())
        if mn<1: p+=(1-mn)**2*10
    return p

def obj(j):
    y=BASE_Y+j
    g,_,_=min_gap(X,y)
    p=viol(y)
    dev=sum((y[IDX[d]]-IDEAL[d])**2 for d in U_DES if IDEAL.get(d) is not None)
    return -g + p + 1.5e-8*dev

t0=time.time()
res=differential_evolution(obj,[(-70,70)]*24,seed=3,maxiter=250,popsize=8,tol=1e-10,
                           mutation=(0.5,1.0),recombination=0.85,polish=False,disp=False)
print('DE %.1fs fun=%.3f'%(time.time()-t0,res.fun))
y=BASE_Y+res.x
g,pair,_=min_gap(X,y)
print('gap=%.4f %s<->%s viol=%.3f'%(g,U_DES[pair[0]],U_DES[pair[1]],viol(y)))
print('jitters',np.round(res.x,1))
json.dump({'x':X.tolist(),'y':y.tolist(),'min_gap':g,'jit':res.x.tolist()},open('scratch_b083_offline/A_de_y_result.json','w',encoding='utf-8'))
