#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从 9.92mil 解出发，小范围x/y搜索把同层焊盘净距推过 10mil。纯离线。"""
import sys, os, json, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import differential_evolution
from gaplib import CS, L, u_pads, pad_r, ideal_y
from fastgap import U_DES, min_gap

IDX = {d: i for i, d in enumerate(U_DES)}
r = json.load(open('scratch_b083_offline/A_de_y_result.json', encoding='utf-8'))
BX = np.array(r['x']); BY = np.array(r['y'])
# 列号
COLX=[375.0,758.2,1138.3,1532.0,1968.8,2348.9,2890.0,3267.0]
COL_OF={}
for ci,cx in enumerate(COLX):
    for d in U_DES:
        if abs(BX[U_DES.index(d)]-cx)<1: COL_OF[d]=ci
COLIDX=np.array([COL_OF[d] for d in U_DES])
COLS=[[d for d in U_DES if COL_OF[d]==ci] for ci in range(8)]

v1=json.load(open('tools/B08_batch/plans/B08-3_FC1/layout_v1_failed.json',encoding='utf-8'))
smd0=[]
for c in CS.values():
    if c['des'] in v1 and c['des'].startswith(('Q','R')):
        v=v1[c['des']]; dv=v['rot']-c['rot']
        for p in c['pins']:
            ox,oy=p['x']-c['x'],p['y']-c['y']
            rx,ry=(-oy,ox) if abs(dv)>0.01 else (ox,oy)
            smd0.append((v['x']+rx,v['y']+ry,pad_r(p)))
smd0=np.array(smd0)
LOC={d:np.array([[p[0],p[1],p[2]] for p in u_pads(d,0,0,90)]) for d in U_DES}

# 变量: dx_c7, dx_c8, dy_c1..c8, 逐片dy(24) ; 背面带随 c8 平移保持 THSMD
NV = 2+8+24

def decode(v):
    x = BX.copy(); y = BY.copy()
    x[COLIDX==6] += v[0]
    x[COLIDX==7] += v[1]
    y += v[2:10][COLIDX] + v[10:]
    shift = v[1]
    return x, y, shift

def softviol(x,y,shift):
    p=0.0
    smd=smd0.copy(); smd[:,0]+=shift
    for col in COLS:
        ys=sorted([(y[IDX[d]],L[d]) for d in col],reverse=True)
        ming=4.0 if len(col)>=4 else 7.0
        for k in range(len(ys)-1):
            g=(ys[k][0]-ys[k][1]/2)-(ys[k+1][0]+ys[k+1][1]/2)
            if g<ming: p+=(ming-g)**2*10
        for yy,ll in ys:
            if yy+ll/2>-11.8: p+=(yy+ll/2+11.8)**2*10
            if yy-ll/2<-3216.2: p+=(-3216.2-(yy-ll/2))**2*10
    # 跨列本体不重叠
    xc=[x[IDX[col[0]]] for col in COLS]
    hw=[max(Wd/2 for Wd in [__import__('gaplib').W[d] for d in col]) for col in COLS]
    for i in range(8):
        for j in range(i+1,8):
            ov=hw[i]+hw[j]-(xc[j]-xc[i])
            if ov>0: p+=ov**2*10
    for oi,d in enumerate(U_DES):
        pts=LOC[d]; px=pts[:,0]+x[oi]; py=pts[:,1]+y[oi]; rr=pts[:,2]
        for jx in (45,145):
            jy=-70+np.round((py+70)/100)*100
            if np.any((-3170<=jy)&(jy<=-70)&(np.hypot(px-jx,py-jy)-rr-31.5<5.5)): p+=20
        dv=np.sqrt((px[:,None]-smd[None,:,0])**2+(py[:,None]-smd[None,:,1])**2)-rr[:,None]-smd[None,:,2]
        mn=float(dv.min())
        if mn<2: p+=(2-mn)**2*15
    return p

def obj(v):
    x,y,sh=decode(v)
    g,_,_=min_gap(x,y)
    return -g + softviol(x,y,sh) + 0.0003*np.sum(v[:10]**2)

B=[(-12,6),(-3,30)]+[(-12,12)]*8+[(-12,12)]*24
t0=time.time()
res=differential_evolution(obj,B,seed=23,maxiter=400,popsize=10,tol=1e-11,
                           mutation=(0.5,1.0),recombination=0.85,polish=False,disp=False)
print('DE %.1fs fun=%.3f'%(time.time()-t0,res.fun))
x,y,sh=decode(res.x); g,p,_=min_gap(x,y)
print('gap=%.4f %s<->%s viol=%.4f dx7=%.1f dx8=%.1f'%(g,U_DES[p[0]],U_DES[p[1]],softviol(x,y,sh),res.x[0],res.x[1]))
json.dump({'x':x.tolist(),'y':y.tolist(),'min_gap':g,'qr_shift':sh,'v':res.x.tolist()},
          open('scratch_b083_offline/A_push10_result.json','w',encoding='utf-8'))
