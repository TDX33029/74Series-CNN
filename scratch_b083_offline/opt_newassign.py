#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段A新列分配：两片PDIP-28列互不相邻，列距按其焊盘半宽放大；y微调优化。纯离线。"""
import sys, os, json, time, random
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from gaplib import CS, L, W, u_pads, pad_r, ideal_y
from fastgap import U_DES, min_gap

IDX = {d: i for i, d in enumerate(U_DES)}
COLS = [
    [380.0,  ['U9038', 'U9037', 'U9046']],              # c1 PDIP20 x3
    [776.0,  ['U9065', 'U9066']],                        # c2 PDIP28 x2
    [1316.0, ['U9072', 'U9073', 'U9079', 'U9074']],      # c3 DIP16(L19.8) x4
    [1696.0, ['U9041', 'U9042', 'U9043']],               # c4 DIP16(L20.4) x3
    [2079.0, ['U9039', 'U9040', 'U9045']],               # c5 PDIP20 x3
    [2619.0, ['U9063', 'U9064']],                        # c6 PDIP28 x2
    [3159.0, ['U9044', 'U9047', 'U9048']],               # c7 DIP16(L20.4) x3
    [3516.0, ['U9186', 'U9050', 'U9049', 'U9071']],      # c8 混合 x4
]
flat=[d for _,c in COLS for d in c]
assert len(flat)==24 and len(set(flat))==24 and set(flat)==set(U_DES), (len(flat), set(U_DES)-set(flat))
CX=[c[0] for c in COLS]; COLS=[c[1] for c in COLS]
COLX=CX
COL_OF={d:ci for ci,col in enumerate(COLS) for d in col}
COLIDX=np.array([COL_OF[d] for d in U_DES])
HW=[max(W[d]/2 for d in col) for col in COLS]
print('x',CX,'hw',[round(h,1) for h in HW])
IDEAL=ideal_y(); IDEAL['U9063']=IDEAL['U9064']=-2295.0; IDEAL['U9071']=-1258.9

# 初始 y：按理想y排序从上往下，body gap 10（非满员）/ 8（满员）
v1=json.load(open('tools/B08_batch/plans/B08-3_FC1/layout_v1_failed.json',encoding='utf-8'))
BASE_Y=np.zeros(24)
for ci,col in enumerate(COLS):
    order=sorted(col,key=lambda d: -(IDEAL[d] if IDEAL.get(d) is not None else -9999))
    y0 = max((IDEAL[d] if IDEAL.get(d) is not None else -2295.0) for d in col) + L[col[0]]/2
    yy=y0
    gap=8.0 if len(col)>=4 else 10.0
    for k,d in enumerate(order):
        BASE_Y[IDX[d]]=yy
        if k<len(order)-1: yy = yy-(L[d]+L[order[k+1]])/2-gap
    # 平移入界
    top=max(BASE_Y[IDX[d]]+L[d]/2 for d in col)
    bot=min(BASE_Y[IDX[d]]-L[d]/2 for d in col)
    if top>-11.8:
        sh=-11.8-top
        for d in col: BASE_Y[IDX[d]]+=sh
    elif bot<-3216.2:
        sh=-3216.2-bot
        for d in col: BASE_Y[IDX[d]]+=sh

X=np.array(CX)[COLIDX]
smd=[]
for c in CS.values():
    if c['des'] in v1 and c['des'].startswith(('Q','R')):
        v=v1[c['des']]; dv=v['rot']-c['rot']
        for p in c['pins']:
            ox,oy=p['x']-c['x'],p['y']-c['y']
            rx,ry=(-oy,ox) if abs(dv)>0.01 else (ox,oy)
            smd.append((v['x']+rx,v['y']+ry,pad_r(p)))
smd=np.array(smd)
LOC={d:np.array([[p[0],p[1],p[2]] for p in u_pads(d,0,0,90)]) for d in U_DES}

def thsmd(y):
    mn=1e9
    for oi,d in enumerate(U_DES):
        pts=LOC[d]; px=pts[:,0]+X[oi]; py=pts[:,1]+y[oi]; rr=pts[:,2]
        dv=np.sqrt((px[:,None]-smd[None,:,0])**2+(py[:,None]-smd[None,:,1])**2)-rr[:,None]-smd[None,:,2]
        mn=min(mn,float(dv.min()))
    return mn

def feasible(y):
    for oi,d in enumerate(U_DES):
        pts=LOC[d].copy(); pts[:,1]+=y[oi]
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
    if thsmd(y)<1.0: return False
    return True

def score(j):
    y=BASE_Y+j
    if not feasible(y): return -1e6
    g,_,_=min_gap(X,y)
    dev=sum((y[IDX[d]]-IDEAL[d])**2 for d in U_DES if IDEAL.get(d) is not None)
    return g-2e-8*dev

from gaplib import min_pad_gap
_ul={d:(X[i],BASE_Y[i],90) for i,d in enumerate(U_DES)}
_bg,_bp=min_pad_gap(_ul)
print('start gap=%.3f worst=%s<->%s feasible=%s'%(min_gap(X,BASE_Y)[0],_bp[0],_bp[1],feasible(BASE_Y)))
best=-1e6; bestj=None; t0=time.time()
for restart in range(14):
    j=np.zeros(24)
    if restart>0:
        rg=random.Random(300+restart)
        j=np.array([rg.uniform(-25,25) for _ in range(24)])
    if not feasible(BASE_Y+j): continue
    for sweep in range(20):
        improved=False
        order=list(range(24)); random.Random(restart*100+sweep).shuffle(order)
        for k in order:
            c0=j[k]; cand=[c0]
            for s in range(-5,6):
                if s==0: continue
                nv=c0+s*6
                if abs(nv)>70: continue
                cand.append(nv)
            bv,bs=c0,score(j)
            for c in cand:
                j[k]=c; sc=score(j)
                if sc>bs: bs,bv=sc,c
            j[k]=bv
            if bv!=c0: improved=True
        if not improved: break
    sc=score(j)
    y=BASE_Y+j; g,_,_=min_gap(X,y)
    print(' restart%2d gap=%.3f score=%.3f'%(restart,g,sc))
    if sc>best: best,bestj=sc,j.copy()
if bestj is None:
    print('NO FEASIBLE'); sys.exit(1)
j=bestj; y=BASE_Y+j; g,p,_=min_gap(X,y)
print('\nFINAL gap=%.4f %s<->%s feasible=%s th=%.2f time=%.1fs'%(g,U_DES[p[0]],U_DES[p[1]],feasible(y),thsmd(y),time.time()-t0))
json.dump({'x':X.tolist(),'y':y.tolist(),'min_gap':g,'cols':[[cx,col] for cx,col in zip(CX,COLS)]},
          open('scratch_b083_offline/A_new_result.json','w',encoding='utf-8'))
for ci,col in enumerate(COLS):
    print(' c%d x=%.1f: %s'%(ci+1,CX[ci],' '.join('%s(%.1f)'%(d,y[IDX[d]]) for d in sorted(col,key=lambda d:-y[IDX[d]]))))
