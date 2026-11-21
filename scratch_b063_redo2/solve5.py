#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06-3_CONV2 阶段2重做 solve5: 固定结构化列分配+列x, 坐标下降逐片调y消同层冲突。
纯离线。
"""
import json,random,math
from collections import defaultdict
import numpy as np
src=open('D:/Document/tempPrj/74Series-CNN/scratch_b063_redo2/solve3.py',encoding='utf-8').read().split('def colx_of')[0]
exec(src)

# 类型池
byt=defaultdict(list)
for d in des_list:
    fp=C[d]['fp']
    if 'PDIP-20_L25.9' in fp:byt['F'].append(d)
    elif 'PDIP-20_L25.4' in fp:byt['E'].append(d)
    elif 'DIP-16_L19.8' in fp:byt['B'].append(d)
    elif 'DIP-16_L20.4' in fp:byt['A'].append(d)
    elif 'PDIP-14_L19.3' in fp:byt['C'].append(d)
    elif 'DIP-14_L19.2' in fp:byt['D'].append(d)
for k in byt:byt[k].sort()

# 9列结构: L(A4) H(C3+D1) L(A3) H(F3) L(A3) H(E3) L(B4) H(C2+E1) L(B4)
spec=[
 ['A']*4, ['C']*3+['D'], ['A']*3, ['F']*3, ['A']*3,
 ['E']*3, ['B']*4, ['C']*2+['E'], ['B']*4,
]
pool={k:list(v) for k,v in byt.items()}
cols=[]
for s in spec:
    seq=[pool[k].pop(0) for k in s]
    cols.append([didx[d] for d in seq])
print('cols',[[des_list[i] for i in c] for c in cols])
print('leftover',{k:len(v) for k,v in pool.items()})
NCOL=9
# 列x: 依据边界所需间距
gaps=[358.0,358.0,355.0,355.0,348.0,353.0,358.0,358.0]
XLEFT=368.0
colx=[XLEFT]
for g in gaps:colx.append(colx[-1]+g)
colx=np.array(colx)
print('colx',np.round(colx,1),'right',colx[-1])
xpos=np.array([colx[ci] for ci,seq in enumerate(cols) for k in seq])

def violations(yp):
    PX=np.concatenate([xp+pad_dx[d] for xp,d in zip(xpos,des_list)])
    PY=np.concatenate([yp[didx[d]]+pad_dy[d] for d in des_list])
    AX=np.concatenate([PX,FX]);AY=np.concatenate([PY,FY])
    dx=AX[EI]-AX[EJ];dy=AY[EI]-AY[EJ];d2=dx*dx+dy*dy
    vs=int(np.sum(d2<RS6))
    vb=int(np.sum(PX-ARu<X0+EDGE)+np.sum(PX+ARu>X1-EDGE)+np.sum(PY-ARu<Y0+EDGE)+np.sum(PY+ARu>Y1-EDGE))
    vbo=0
    for i in range(N):
        ax1=xpos[i]-WS[i]/2;ax2=xpos[i]+WS[i]/2;ay1=yp[i]-HL[i];ay2=yp[i]+HL[i]
        for j in range(i+1,N):
            bx1=xpos[j]-WS[j]/2;bx2=xpos[j]+WS[j]/2;by1=yp[j]-HL[j];by2=yp[j]+HL[j]
            ox=min(ax2,bx2)-max(ax1,bx1);oy=min(ay2,by2)-max(ay1,by1)
            if ox>0 and oy>0 and ox*oy>4:vbo+=1
    td=PX[:,None]-SX[None,:];tdy=PY[:,None]-SY[None,:];t2=td*td+tdy*tdy
    vt=int(np.sum((t2<RTH2)&THEL))
    return vs,vb,vbo,vt

def pack(phases):
    yp=np.zeros(N)
    for ci,seq in enumerate(cols):
        n=len(seq);gs=[half[des_list[k]] for k in seq]
        pu=[pup[des_list[k]] for k in seq];pd=[pdn[des_list[k]] for k in seq]
        base=sum(gs);TARGET=10.0
        avail=(Y1-Y0)-2*EDGE
        need=base+(n-1)*TARGET+pu[0]+pd[-1]
        g=TARGET if need<=avail else (avail-base-pu[0]-pd[-1])/(n-1)
        y=Y1-EDGE-pu[0]+phases[ci]
        for k,ii in enumerate(seq):
            if k>0:y-=(gs[k-1]+gs[k]+g)
            yp[ii]=y
    return yp

def feasible_col(yp,ci):
    """列内相邻间隙>=7 且 顺序保持"""
    seq=cols[ci]
    for k in range(len(seq)-1):
        a,b=seq[k],seq[k+1]
        sep=yp[a]-yp[b]
        if sep < half[des_list[a]]+half[des_list[b]]+7: return False
    return True

best=(1e9,None,None)
random.seed(11)
for restart in range(12):
    phases=[0.0 if len(cols[ci])==4 else -random.uniform(0,500) for ci in range(NCOL)]
    yp=pack(phases)
    cur=sum(violations(yp))
    # 坐标下降
    for sweeps in range(12):
        improved=False
        for i in range(N):
            ci=next(k for k,seq in enumerate(cols) if i in seq)
            old=yp[i]
            for delta in [5,-5,15,-15,35,-35,60,-60,100,-100,150,-150,250,-250,400,-400]:
                cand=old+delta
                yp[i]=cand
                if not feasible_col(yp,ci):
                    yp[i]=old;continue
                v=sum(violations(yp))
                if v<cur:
                    cur=v;improved=True;old=cand
                else:
                    yp[i]=old
        if cur==0:break
        if not improved and sweeps>3:break
    d=violations(yp);tot=sum(d)
    print('restart',restart,'total',tot,'detail',d,flush=True)
    if tot<best[0]:best=(tot,yp.copy(),d)
    if best[0]==0:break

print('BEST',best[0],best[2])
yp=best[1]
layout={}
for ci,seq in enumerate(cols):
    for k in seq:
        d=des_list[k]
        layout[d]={'x':round(float(xpos[k]),2),'y':round(float(yp[k]),2),'rot':90,'layer':1}
OUT=ROOT+'/tools/B06_batch/plans/B06-3_CONV2/layout.json'
json.dump(layout,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump({'cols':[[des_list[i] for i in c] for c in cols],'colx':colx.tolist(),
           'detail':best[2],'minSep':min(yp[c[0]]-yp[c[1]]-half[des_list[c[0]]]-half[des_list[c[1]]] for c in cols if len(c)>1)},
          open(ROOT+'/scratch_b063_redo2/solve5_debug.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT)
