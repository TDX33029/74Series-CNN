#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段A最终优化：v1列x基准(本体零重叠) + 逐芯片y微调，跨列本体不重叠，焊盘净距最大化。纯离线。"""
import sys, os, json, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from gaplib import CS, L, W, u_pads, pad_r, ideal_y
from fastgap import U_DES, min_gap

IDX = {d: i for i, d in enumerate(U_DES)}
v1 = json.load(open('tools/B08_batch/plans/B08-3_FC1/layout_v1_failed.json', encoding='utf-8'))
BASE_X = np.array([v1[d]['x'] for d in U_DES])
BASE_Y = np.array([v1[d]['y'] for d in U_DES])
COLX = [375.0, 758.2, 1138.3, 1532.0, 1968.8, 2348.9, 2890.0, 3267.0]
COL_OF = {}
for ci, cx in enumerate(COLX):
    for d in U_DES:
        if abs(v1[d]['x'] - cx) < 1:
            COL_OF[d] = ci
COLIDX = np.array([COL_OF[d] for d in U_DES])
COLS = [[d for d in U_DES if COL_OF[d] == ci] for ci in range(8)]
HW = [max(W[d] / 2 for d in col) for col in COLS]
print('halfwidths', [round(h, 1) for h in HW])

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

# x 变量边界（围绕 v1，跨列本体不重叠由约束保证）
XB = [(-3, 50), (-2.5, 2.5), (-2.5, 2.5), (-2.5, 2.5), (-3, 3), (-2.5, 2.5), (-45, 5), (-5, 25)]


def decode(v):
    return BASE_X + v[:8][COLIDX], BASE_Y + v[8:]


def thsmd(x, y):
    mn = 1e9
    for oi, d in enumerate(U_DES):
        pts = LOC[d]; px = pts[:,0]+x[oi]; py = pts[:,1]+y[oi]; rr = pts[:,2]
        dv = np.sqrt((px[:,None]-smd[None,:,0])**2+(py[:,None]-smd[None,:,1])**2)-rr[:,None]-smd[None,:,2]
        mn = min(mn, float(dv.min()))
    return mn


def feasible(x, y, xc):
    # 跨列本体不重叠
    for i in range(8):
        for j in range(i+1, 8):
            if xc[j] - xc[i] < HW[i] + HW[j] - 0.001:
                return False
    for oi, d in enumerate(U_DES):
        pts = LOC[d].copy(); pts[:,0]+=x[oi]; pts[:,1]+=y[oi]
        px, py, rr = pts[:,0], pts[:,1], pts[:,2]
        if np.any(px-rr<11.8) or np.any(px+rr>3925.2) or np.any(py+rr>-11.8) or np.any(py-rr<-3216.2): return False
        for jx in (45,145):
            jy=-70+np.round((py+70)/100)*100
            if np.any((-3170<=jy)&(jy<=-70)&(np.hypot(px-jx,py-jy)-rr-31.5<5.5)): return False
    for col in COLS:
        ys=sorted([(y[IDX[d]],L[d]) for d in col],reverse=True)
        ming = 4.0 if len(col)>=4 else 7.0
        for k in range(len(ys)-1):
            if (ys[k][0]-ys[k][1]/2)-(ys[k+1][0]+ys[k+1][1]/2) < ming: return False
    if thsmd(x,y)<1.0: return False
    return True


def score(v):
    x,y=decode(v)
    xc=np.array([x[IDX[col[0]]] for col in COLS])
    if not feasible(x,y,xc): return -1e6
    g,_,_=min_gap(x,y)
    dev=sum((y[IDX[d]]-IDEAL[d])**2 for d in U_DES if IDEAL.get(d) is not None)
    return g - 3e-8*dev - 0.0005*np.sum(v[:8]**2)


# 起点：v1 + 修复列内间隙到 >=7（非满员）
repair=BASE_Y.copy()
for col in COLS:
    ys=sorted(col,key=lambda d:-repair[IDX[d]])
    for k in range(len(ys)-1):
        a,b=ys[k],ys[k+1]
        g=(repair[IDX[a]]-L[a]/2)-(repair[IDX[b]]+L[b]/2)
        need=max(0.0,7.5-g)
        if need>0:
            for d2 in ys[k+1:]: repair[IDX[d2]]-=need
BASE_Y=repair
v=np.zeros(32)
print('start gap=%.3f'%(min_gap(*decode(v))[0]))
best=-1e6; bestv=None
t0=time.time()
for restart in range(10):
    v=np.zeros(32)
    if restart>0:
        rng0=random.Random(100+restart)
        for k in range(8): v[k]=rng0.uniform(*XB[k])*0.3
        for k in range(8,32): v[k]=rng0.uniform(-20,20)
    cur=score(v)
    for sweep in range(20):
        improved=False
        order=list(range(32)); random.Random(restart*100+sweep).shuffle(order)
        for k in order:
            c0=v[k]; cand=[c0]
            step=5 if k<8 else 8
            for s in range(-4,5):
                if s==0: continue
                nv=c0+s*step
                lo,hi=XB[k] if k<8 else (-95,95)
                if nv<lo or nv>hi: continue
                cand.append(nv)
            bv,bs=c0,score(v)
            for c in cand:
                v[k]=c; sc=score(v)
                if sc>bs: bs,bv=sc,c
            v[k]=bv
            if bv!=c0: improved=True
        cur=score(v)
        if not improved: break
    if cur>best:
        best=cur; bestv=v.copy()
    x,y=decode(v); g,_,_=min_gap(x,y)
    print(' restart%d gap=%.3f score=%.3f'%(restart,g,cur))
v=bestv
x,y=decode(v); g,p,_=min_gap(x,y)
xc=np.array([x[IDX[col[0]]] for col in COLS])
print('\nFINAL gap=%.4f %s<->%s feasible=%s th=%.2f'%(g,U_DES[p[0]],U_DES[p[1]],feasible(x,y,xc),thsmd(x,y)))
print('time %.1fs'%(time.time()-t0))
json.dump({'x':x.tolist(),'y':y.tolist(),'v':v.tolist(),'min_gap':g},open('scratch_b083_offline/A_final2_result.json','w',encoding='utf-8'))
for ci,col in enumerate(COLS):
    print(' c%d x=%.1f: %s'%(ci+1,xc[ci],' '.join('%s(%.1f)'%(d,y[IDX[d]]) for d in sorted(col,key=lambda d:-y[IDX[d]]))))
