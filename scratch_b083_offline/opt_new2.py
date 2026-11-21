#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""新列分配优化：列级y平移 + 逐片y微调（软约束搜索）。纯离线。"""
import sys, os, json, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from scipy.optimize import differential_evolution
from gaplib import CS, L, W, u_pads, pad_r, ideal_y
from fastgap import U_DES, min_gap

IDX = {d: i for i, d in enumerate(U_DES)}
COLSPEC = [
    [380.0,  ['U9038', 'U9037', 'U9046']],
    [776.0,  ['U9065', 'U9066']],
    [1316.0, ['U9072', 'U9073', 'U9079', 'U9074']],
    [1696.0, ['U9041', 'U9042', 'U9043']],
    [2079.0, ['U9039', 'U9040', 'U9045']],
    [2619.0, ['U9063', 'U9064']],
    [3159.0, ['U9044', 'U9047', 'U9048']],
    [3516.0, ['U9186', 'U9050', 'U9049', 'U9071']],
]
CX = [c[0] for c in COLSPEC]; COLS = [c[1] for c in COLSPEC]
COL_OF = {d: ci for ci, col in enumerate(COLS) for d in col}
COLIDX = np.array([COL_OF[d] for d in U_DES])
X = np.array(CX)[COLIDX]
IDEAL = ideal_y(); IDEAL['U9063'] = IDEAL['U9064'] = -2295.0; IDEAL['U9071'] = -1258.9

# 初始 y
BASE_Y = np.zeros(24)
for ci, col in enumerate(COLS):
    order = sorted(col, key=lambda d: -(IDEAL[d] if IDEAL.get(d) is not None else -9999))
    top = (IDEAL.get(order[0]) if IDEAL.get(order[0]) is not None else -2295.0)
    yy = top
    gap = 8.0 if len(col) >= 4 else 10.0
    for k, d in enumerate(order):
        BASE_Y[IDX[d]] = yy
        if k < len(order)-1:
            yy = yy - (L[d]+L[order[k+1]])/2 - gap
    tg = max(BASE_Y[IDX[d]]+L[d]/2 for d in col)
    bg = min(BASE_Y[IDX[d]]-L[d]/2 for d in col)
    if tg > -11.8:
        for d in col: BASE_Y[IDX[d]] += (-11.8-tg)
    elif bg < -3216.2:
        for d in col: BASE_Y[IDX[d]] += (-3216.2-bg)

v1 = json.load(open('tools/B08_batch/plans/B08-3_FC1/layout_v1_failed.json', encoding='utf-8'))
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

def yfrom(v):
    return BASE_Y + v[:8][COLIDX] + v[8:]

def softviol(y):
    p = 0.0
    for col in COLS:
        ys = sorted([(y[IDX[d]], L[d]) for d in col], reverse=True)
        ming = 4.0 if len(col) >= 4 else 7.0
        for k in range(len(ys)-1):
            g = (ys[k][0]-ys[k][1]/2)-(ys[k+1][0]+ys[k+1][1]/2)
            if g < ming: p += (ming-g)**2*8
        for yy, ll in ys:
            if yy+ll/2 > -11.8: p += (yy+ll/2+11.8)**2*8
            if yy-ll/2 < -3216.2: p += (-3216.2-(yy-ll/2))**2*8
    for oi,d in enumerate(U_DES):
        pts=LOC[d]; px=pts[:,0]+X[oi]; py=pts[:,1]+y[oi]; rr=pts[:,2]
        for jx in (45,145):
            jy=-70+np.round((py+70)/100)*100
            ok=(-3170<=jy)&(jy<=-70)
            if np.any(ok&(np.hypot(px-jx,py-jy)-rr-31.5<5.5)): p += 20
        dv=np.sqrt((px[:,None]-smd[None,:,0])**2+(py[:,None]-smd[None,:,1])**2)-rr[:,None]-smd[None,:,2]
        mn=float(dv.min())
        if mn < 1: p += (1-mn)**2*15
    return p

def obj(v):
    y = yfrom(v)
    g, _, _ = min_gap(X, y)
    p = softviol(y)
    dev = sum((y[IDX[d]]-IDEAL[d])**2 for d in U_DES if IDEAL.get(d) is not None)
    return -g + p + 1.2e-8*dev + 0.0002*np.sum(v[:8]**2)

def hard_ok(y):
    return softviol(y) < 1e-6

t0 = time.time()
B = [(-70,70)]*8 + [(-25,25)]*24
res = differential_evolution(obj, B, seed=17, maxiter=320, popsize=10, tol=1e-10,
                             mutation=(0.5,1.0), recombination=0.8, polish=False, disp=False)
print('DE %.1fs fun=%.3f'%(time.time()-t0, res.fun))
v = res.x
y = yfrom(v)
g, pair, _ = min_gap(X, y)
print('gap=%.4f %s<->%s softviol=%.4f'%(g, U_DES[pair[0]], U_DES[pair[1]], softviol(y)))
print('cy', np.round(v[:8],1))

# 坐标精修（仅接受硬可行）
def hscore(v):
    y=yfrom(v)
    if not hard_ok(y): return -1e6
    g,_,_=min_gap(X,y)
    dev=sum((y[IDX[d]]-IDEAL[d])**2 for d in U_DES if IDEAL.get(d) is not None)
    return g-1.2e-8*dev

for sweep in range(20):
    improved=False
    order=list(range(32)); random.Random(77+sweep).shuffle(order)
    for k in order:
        c0=v[k]; cand=[c0]
        step = 4
        for s in range(-4,5):
            if s==0: continue
            nv=c0+s*step
            if abs(nv)>90: continue
            cand.append(nv)
        bv,bs=c0,hscore(v)
        for c in cand:
            v[k]=c; sc=hscore(v)
            if sc>bs: bs,bv=sc,c
        v[k]=bv
        if bv!=c0: improved=True
    if not improved: break
y=yfrom(v); g,p,_=min_gap(X,y)
print('\nFINAL gap=%.4f %s<->%s hardok=%s soft=%.4f'%(g,U_DES[p[0]],U_DES[p[1]],hard_ok(y),softviol(y)))
json.dump({'x':X.tolist(),'y':y.tolist(),'min_gap':g,'cols':[[cx,col] for cx,col in zip(CX,COLS)]},
          open('scratch_b083_offline/A_new2_result.json','w',encoding='utf-8'))
for ci,col in enumerate(COLS):
    print(' c%d x=%.1f: %s'%(ci+1,CX[ci],' '.join('%s(%.1f)'%(d,y[IDX[d]]) for d in sorted(col,key=lambda d:-y[IDX[d]]))))
