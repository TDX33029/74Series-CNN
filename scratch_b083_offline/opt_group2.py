#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段A终版2：DE搜索列组x平移 + 列级y平移，再逐片精修。纯离线。"""
import sys, os, json, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import differential_evolution
from gaplib import CS, L, W, u_pads, pad_r, ideal_y
from fastgap import U_DES, min_gap

IDX = {d: i for i, d in enumerate(U_DES)}
v1 = json.load(open('tools/B08_batch/plans/B08-3_FC1/layout_v1_failed.json', encoding='utf-8'))
BASE_X = np.array([v1[d]['x'] for d in U_DES]); BASE_Y = np.array([v1[d]['y'] for d in U_DES])
COLX = [375.0, 758.2, 1138.3, 1532.0, 1968.8, 2348.9, 2890.0, 3267.0]
COL_OF = {}
for ci, cx in enumerate(COLX):
    for d in U_DES:
        if abs(v1[d]['x'] - cx) < 1: COL_OF[d] = ci
COLIDX = np.array([COL_OF[d] for d in U_DES])
COLS = [[d for d in U_DES if COL_OF[d] == ci] for ci in range(8)]
HW = [max(W[d] / 2 for d in col) for col in COLS]
GROUPS = [[0], [1, 2, 3], [4, 5], [6], [7]]
GRP_OF = {ci: gi for gi, g in enumerate(GROUPS) for ci in g}
GRIDX = np.array([GRP_OF[COL_OF[d]] for d in U_DES])
NG = len(GROUPS)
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
# 修复起始列内间隙到 >=7.5
for col in COLS:
    ys = sorted(col, key=lambda d: -BASE_Y[IDX[d]])
    for k in range(len(ys)-1):
        a,b=ys[k],ys[k+1]
        need=max(0.0,7.5-((BASE_Y[IDX[a]]-L[a]/2)-(BASE_Y[IDX[b]]+L[b]/2)))
        if need>0:
            for d2 in ys[k+1:]: BASE_Y[IDX[d2]]-=need

def decode_col(v):
    gx = v[:NG]; cy = v[NG:]
    x = BASE_X + gx[GRIDX]
    y = BASE_Y + cy[COLIDX]
    return x, y

def decode_full(v):
    gx=v[:NG]; cy=v[NG:NG+8]; jy=v[NG+8:]
    x=BASE_X+gx[GRIDX]
    y=BASE_Y+cy[COLIDX]+jy
    return x,y

def feasible(x,y):
    xc=np.array([x[IDX[col[0]]] for col in COLS])
    for i in range(8):
        for j in range(i+1,8):
            if xc[j]-xc[i]<HW[i]+HW[j]-0.001: return False
    for oi,d in enumerate(U_DES):
        pts=LOC[d].copy(); pts[:,0]+=x[oi]; pts[:,1]+=y[oi]
        px,py,rr=pts[:,0],pts[:,1],pts[:,2]
        if np.any(px-rr<11.8) or np.any(px+rr>3925.2) or np.any(py+rr>-11.8) or np.any(py-rr<-3216.2): return False
        for jx in (45,145):
            jy=-70+np.round((py+70)/100)*100
            if np.any((-3170<=jy)&(jy<=-70)&(np.hypot(px-jx,py-jy)-rr-31.5<5.5)): return False
    for col in COLS:
        ys=sorted([(y[IDX[d]],L[d]) for d in col],reverse=True)
        ming=4.0 if len(col)>=4 else 7.0
        for k in range(len(ys)-1):
            if (ys[k][0]-ys[k][1]/2)-(ys[k+1][0]+ys[k+1][1]/2)<ming: return False
    # thsmd
    for oi,d in enumerate(U_DES):
        pts=LOC[d]; px=pts[:,0]+x[oi]; py=pts[:,1]+y[oi]; rr=pts[:,2]
        dv=np.sqrt((px[:,None]-smd[None,:,0])**2+(py[:,None]-smd[None,:,1])**2)-rr[:,None]-smd[None,:,2]
        if float(dv.min())<1.0: return False
    return True

def obj_col(v):
    x,y=decode_col(v)
    if not feasible(x,y): return 1000+np.sum(np.abs(v))
    g,_,_=min_gap(x,y)
    dev=sum((y[IDX[d]]-IDEAL[d])**2 for d in U_DES if IDEAL.get(d) is not None)
    return -g + 3e-8*dev + 0.0004*np.sum(v[:NG]**2)

B=[(0,0),(-25,25),(-25,25),(-25,25),(-25,25),(-25,25),(-25,25),(-25,25)]+[(-90,90)]*8
t0=time.time()
res=differential_evolution(obj_col,B,seed=7,maxiter=300,popsize=12,tol=1e-10,
                           mutation=(0.5,1.0),recombination=0.85,polish=False,disp=False)
print('DE %.1fs fun=%.3f'%(time.time()-t0,res.fun))
x,y=decode_col(res.x)
g,p,_=min_gap(x,y)
print('col-level gap=%.4f feasible=%s'%(g,feasible(x,y)))
print(' gx',np.round(res.x[:NG],1),' cy',np.round(res.x[NG:],1))

# 逐片精修
v=np.concatenate([res.x[:NG],res.x[NG:],np.zeros(24)])
def obj_full(v):
    x,y=decode_full(v)
    if not feasible(x,y): return 1000+np.sum(np.abs(v))
    g,_,_=min_gap(x,y)
    dev=sum((y[IDX[d]]-IDEAL[d])**2 for d in U_DES if IDEAL.get(d) is not None)
    return -g + 2e-8*dev + 0.0003*np.sum(v[:NG]**2)

cur=obj_full(v)
for sweep in range(8):
    improved=False
    order=list(range(NG+8,NG+32)); random.Random(31+sweep).shuffle(order)
    for k in order:
        c0=v[k]; cand=[c0]
        for s in range(-4,5):
            if s==0: continue
            nv=c0+s*5
            if abs(nv)>35: continue
            cand.append(nv)
        bv,bs=c0,obj_full(v)
        for c in cand:
            v[k]=c; sc=obj_full(v)
            if sc<bs: bs,bv=sc,c
        v[k]=bv
        if bv!=c0: improved=True
    if not improved: break
x,y=decode_full(v); g,p,_=min_gap(x,y)
print('\nFINAL gap=%.4f %s<->%s feasible=%s'%(g,U_DES[p[0]],U_DES[p[1]],feasible(x,y)))
json.dump({'x':x.tolist(),'y':y.tolist(),'v':v.tolist(),'min_gap':g},open('scratch_b083_offline/A_final2_result.json','w',encoding='utf-8'))
xc=np.array([x[IDX[col[0]]] for col in COLS])
for ci,col in enumerate(COLS):
    print(' c%d x=%.1f: %s'%(ci+1,xc[ci],' '.join('%s(%.1f)'%(d,y[IDX[d]]) for d in sorted(col,key=lambda d:-y[IDX[d]]))))
