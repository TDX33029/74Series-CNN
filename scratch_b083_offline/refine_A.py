#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段A终优化：从 A_jitter_result + c7左移8 出发，局部搜索最大化同层焊盘净距。纯离线。"""
import sys, os, json, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from gaplib import CS, L, u_pads, pad_r, ideal_y
from fastgap import U_DES, min_gap

IDX = {d: i for i, d in enumerate(U_DES)}
r = json.load(open('scratch_b083_offline/A_jitter_result.json'))
BASE_X = np.array(r['x']); BASE_Y = np.array(r['y'])
# c7 左移 8
for i, d in enumerate(U_DES):
    if abs(BASE_X[i] - 2890) < 1:
        BASE_X[i] -= 8.0
COLX = sorted(set(round(float(v), 1) for v in BASE_X))
def colof(x): return min(range(len(COLX)), key=lambda i: abs(COLX[i]-x))
COLIDX = np.array([colof(BASE_X[i]) for i in range(24)])
COLS = [[U_DES[i] for i in range(24) if COLIDX[i] == ci] for ci in range(8)]

IDEAL = ideal_y(); IDEAL['U9063'] = IDEAL['U9064'] = -2295.0; IDEAL['U9071'] = -1258.9
smd = []
v1 = json.load(open('tools/B08_batch/plans/B08-3_FC1/layout.json', encoding='utf-8'))
for c in CS.values():
    if c['des'] in v1 and c['des'].startswith(('Q', 'R')):
        v = v1[c['des']]; dv = v['rot'] - c['rot']
        for p in c['pins']:
            ox, oy = p['x']-c['x'], p['y']-c['y']
            rx, ry = (-oy, ox) if abs(dv) > 0.01 else (ox, oy)
            smd.append((v['x']+rx, v['y']+ry, pad_r(p)))
smd = np.array(smd)
LOC = {d: np.array([[p[0], p[1], p[2]] for p in u_pads(d, 0, 0, 90)]) for d in U_DES}

def decode(v):
    return BASE_X + v[:8][COLIDX], BASE_Y + v[8:]

def thsmd(x, y):
    mn = 1e9
    for oi, d in enumerate(U_DES):
        pts = LOC[d]; px = pts[:,0]+x[oi]; py = pts[:,1]+y[oi]; rr = pts[:,2]
        dv = np.sqrt((px[:,None]-smd[None,:,0])**2+(py[:,None]-smd[None,:,1])**2)-rr[:,None]-smd[None,:,2]
        mn = min(mn, float(dv.min()))
    return mn

def feasible(x, y):
    for oi, d in enumerate(U_DES):
        pts = LOC[d].copy(); pts[:,0]+=x[oi]; pts[:,1]+=y[oi]
        px, py, rr = pts[:,0], pts[:,1], pts[:,2]
        if np.any(px-rr<11.8) or np.any(px+rr>3925.2) or np.any(py+rr>-11.8) or np.any(py-rr<-3216.2): return False
        for jx in (45,145):
            jy=-70+np.round((py+70)/100)*100
            if np.any((-3170<=jy)&(jy<=-70)&(np.hypot(px-jx,py-jy)-rr-31.5<8)): return False
    for col in COLS:
        ys=sorted([(y[IDX[d]],L[d]) for d in col],reverse=True)
        ming = 4.5 if len(col) >= 4 else 7.5
        for k in range(len(ys)-1):
            if (ys[k][0]-ys[k][1]/2)-(ys[k+1][0]+ys[k+1][1]/2) < ming: return False
    if thsmd(x,y)<2: return False
    return True

def body_pref(y):
    p = 0.0
    for col in COLS:
        if len(col) >= 4: continue
        ys=sorted([(y[IDX[d]],L[d]) for d in col],reverse=True)
        for k in range(len(ys)-1):
            g=(ys[k][0]-ys[k][1]/2)-(ys[k+1][0]+ys[k+1][1]/2)
            if g<8 or g>13: p += 0.06*(g-10.5)**2
    return p

def score(v):
    x,y=decode(v)
    if not feasible(x,y): return -1e6
    g,_,_=min_gap(x,y)
    dev=sum((y[IDX[d]]-IDEAL[d])**2 for d in U_DES if IDEAL.get(d) is not None)
    return g - 1e-7*dev - 0.002*np.sum(v[:8]**2) - body_pref(y)

v=np.zeros(32)
# 修复起始方案的列内本体间隙（非满员列目标 >=8）
for col in COLS:
    ys=sorted(col,key=lambda d:-BASE_Y[IDX[d]])
    for k in range(len(ys)-1):
        a,b=ys[k],ys[k+1]
        ia,ib=IDX[a],IDX[b]
        g=(BASE_Y[ia]-L[a]/2)-(BASE_Y[ib]+L[b]/2)
        need=max(0.0,8.0-g)
        if need>0:
            for d2 in ys[k+1:]:
                BASE_Y[IDX[d2]] -= need
print('start gap=%.3f score=%.3f'%(min_gap(*decode(v))[0],score(v)))
t0=time.time(); rng=random.Random(11)
for sweep in range(18):
    improved=False
    order=list(range(32)); rng.shuffle(order)
    for k in order:
        cur=v[k]; cand=[cur]
        step=6 if k<8 else 5
        for s in range(-4,5):
            if s==0: continue
            nv=cur+s*step
            if abs(nv)>(22 if k<8 else 22): continue
            cand.append(nv)
        bv,best=cur,score(v)
        for c in cand:
            v[k]=c; sc=score(v)
            if sc>best: best,bv=sc,c
        v[k]=bv
        if bv!=cur: improved=True
    x,y=decode(v); g,p,_=min_gap(x,y)
    print(' sweep%2d gap=%.3f score=%.3f th=%.2f dx=%s dyMax=%.1f'%(sweep,g,score(v),thsmd(x,y),np.round(v[:8],1),np.max(np.abs(v[8:]))))
    if not improved: break
x,y=decode(v); g,p,_=min_gap(x,y)
print('\nFINAL gap=%.4f %s<->%s th=%.2f'%(g,U_DES[p[0]],U_DES[p[1]],thsmd(x,y)))
json.dump({'x':x.tolist(),'y':y.tolist(),'v':v.tolist(),'min_gap':g},open('scratch_b083_offline/A_final_result.json','w',encoding='utf-8'))
for ci,col in enumerate(COLS):
    print(' c%d x=%.1f: %s'%(ci+1,x[IDX[col[0]]],' '.join('%s(%.1f)'%(d,y[IDX[d]]) for d in sorted(col,key=lambda d:-y[IDX[d]]))))
