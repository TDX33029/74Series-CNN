#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06-3_CONV2 阶段2重做: 9列 A/H 交替结构, A列2片(相位可自由调), H列放重型片。
列间距按 A-{C,F,E,D} 所需(含50mil相位错开)分配, 总跨度<=3200-368。
纯离线, 用 solve3 的精确评估器搜索A列相位使同层间隙全合规。
"""
import json,re,random,math
from collections import defaultdict
import numpy as np
src=open('D:/Document/tempPrj/74Series-CNN/scratch_b063_redo2/solve3.py',encoding='utf-8').read().split('def colx_of')[0]
exec(src)   # 复用 solve3 的几何与静态结构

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
print({k:len(v) for k,v in byt.items()})

# 9列: A H A H A H A H A ; A=10(每列2), H: C4,F3,E3,(C1+D1+E1)=3
plan_types=['A','C','A','F','A','E','A','CDE','A']
# H列内容
Hcols={1:['C']*4,3:['F']*3,5:['E']*3,7:['C','D','E']}
# 列间距 (8个): 依据 A-H 边界所需, 左右对称
gaps=[353.5,353.5,355.5,355.5,348.5,348.5,358.5,358.5]
XLEFT=368.0
colx=[XLEFT]
for g in gaps:colx.append(colx[-1]+g)
print('colx',[round(x,2) for x in colx],'right',colx[-1])

pool={k:list(v) for k,v in byt.items()}
cols=[]
for ci,t in enumerate(plan_types):
    if t=='A':seq=[pool['A'].pop(0),pool['A'].pop(0)]
    else:seq=[pool[k].pop(0) for k in Hcols[ci]]
    cols.append([didx[d] for d in seq])
print('cols',[[des_list[i] for i in c] for c in cols])
print('leftover',{k:len(v) for k,v in pool.items()})

# A列相位搜索: 每列 shift 在 [-900,0]; H列 shift=0
def build_shift(cols,colx,shifts):
    ypos=[0.0]*N;xpos=[0.0]*N;gg=[]
    for ci,seq0 in enumerate(cols):
        seq=[des_list[k] for k in seq0];n=len(seq)
        base=sum(half[d] for d in seq);TARGET=10.0
        need=base+(n-1)*TARGET+pup[seq[0]]+pdn[seq[-1]];avail=(Y1-Y0)-2*EDGE
        g=TARGET if need<=avail else (avail-base-pup[seq[0]]-pdn[seq[-1]])/(n-1)
        gg.append(g)
        y=Y1-EDGE-pup[seq[0]]+shifts[ci]
        for k,d in enumerate(seq):
            if k>0:y-=(half[seq[k-1]]+half[d]+g)
            ypos[didx[d]]=y;xpos[didx[d]]=colx[ci]
    return np.array(ypos),np.array(xpos),gg

def eval_shift(shifts):
    yp,xp,gg=build_shift(cols,colx,shifts)
    PX=np.concatenate([xp[didx[d]]+pad_dx[d] for d in des_list])
    PY=np.concatenate([yp[didx[d]]+pad_dy[d] for d in des_list])
    AX=np.concatenate([PX,FX]);AY=np.concatenate([PY,FY])
    dx=AX[EI]-AX[EJ];dy=AY[EI]-AY[EJ];d2=dx*dx+dy*dy
    vs=int(np.sum(d2<RS6))
    vb=int(np.sum(PX-ARu<X0+EDGE)+np.sum(PX+ARu>X1-EDGE)+np.sum(PY-ARu<Y0+EDGE)+np.sum(PY+ARu>Y1-EDGE))
    vbo=0
    for i in range(N):
        ax1=xp[i]-WS[i]/2;ax2=xp[i]+WS[i]/2;ay1=yp[i]-HL[i];ay2=yp[i]+HL[i]
        for j in range(i+1,N):
            bx1=xp[j]-WS[j]/2;bx2=xp[j]+WS[j]/2;by1=yp[j]-HL[j];by2=yp[j]+HL[j]
            ox=min(ax2,bx2)-max(ax1,bx1);oy=min(ay2,by2)-max(ay1,by1)
            if ox>0 and oy>0 and ox*oy>4:vbo+=1
    td=PX[:,None]-SX[None,:];tdy=PY[:,None]-SY[None,:];t2=td*td+tdy*tdy
    vt=int(np.sum((t2<RTH2)&THEL))
    return vs+vb+vbo+vt,(vs,vb,vbo,vt)

# 搜索: A列索引 0,2,4,6,8; H列0
Aidx=[0,2,4,6,8]
best=(1e9,None)
random.seed(7)
for restart in range(30):
    sh=[0.0]*9
    for i in Aidx:sh[i]=-random.uniform(0,800)
    cur,_=eval_shift(sh)
    for it in range(3000):
        i=random.choice(Aidx)
        old=sh[i];sh[i]=min(0.0,old+random.uniform(-40,40))
        v,_=eval_shift(sh)
        if v<=cur:cur=v
        else:sh[i]=old
        if cur==0:break
    if cur<best[0]:best=(cur,list(sh))
    print('restart',restart,'best',cur,flush=True)
    if best[0]==0:break
print('BEST',best)
shifts=best[1]
yp,xp,gg=build_shift(cols,colx,shifts)
_,detail=eval_shift(shifts)
print('detail',detail,'gaps',[round(g,2) for g in gg])
layout={}
for ci,seq0 in enumerate(cols):
    for k in seq0:
        d=des_list[k]
        layout[d]={'x':round(float(xp[k]),2),'y':round(float(yp[k]),2),'rot':90,'layer':1}
OUT=ROOT+'/tools/B06_batch/plans/B06-3_CONV2/layout.json'
json.dump(layout,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump({'shifts':shifts,'colx':colx,'detail':detail,'gaps':[round(g,2) for g in gg],
           'cols':[[des_list[i] for i in c] for c in cols]},
          open(ROOT+'/scratch_b063_redo2/construct2_debug.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT)
