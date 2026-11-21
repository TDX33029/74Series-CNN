#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""construct3: 9列 M/L交替结构化布局 + 逐片y相位坐标下降, 求 strict_check_all hard=0。
M列=4片中型(A/B/C/D), L列=2~3片大型(E/F)。列间距按边界所需分配。纯离线。
"""
import json,random,math
from collections import defaultdict
src=open('D:/Document/tempPrj/74Series-CNN/scratch_b063_redo2/solve3.py',encoding='utf-8').read().split('def colx_of')[0]
exec(src)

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

# 列内容(索引): M L M L M M L M M ; 大列在 1,3,6
spec=[
 ['A']*4,                 #0 M
 ['F']*3,                 #1 L
 ['A']*3+['D'],           #2 M
 ['E']*2,                 #3 L
 ['B']*4,                 #4 M
 ['B']*4,                 #5 M
 ['E']*2,                 #6 L
 ['C']*3+['A'],           #7 M
 ['C']*2+['A']*2,         #8 M
]
pool={k:list(v) for k,v in byt.items()}
cols=[]
for s in spec:
    seq=[pool[k].pop(0) for k in s]
    cols.append([didx[d] for d in seq])
print('cols',[[des_list[i] for i in c] for c in cols])
print('leftover',{k:len(v) for k,v in pool.items()})
assert all(len(v)==0 for v in pool.values())

# 列x
gaps=[355.0,355.0,355.0,355.0,340.0,355.0,355.0,340.0]
XLEFT=380.0
colx=[XLEFT]
for g in gaps:colx.append(colx[-1]+g)
colx=np.array(colx)
print('colx',np.round(colx,1),'right',colx[-1])
xpos=np.array([colx[ci] for ci,seq in enumerate(cols) for k in seq])

def viols(yp):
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
        base=sum(gs);TARGET=10.0;avail=(Y1-Y0)-2*EDGE
        need=base+(n-1)*TARGET+pu[0]+pd[-1]
        g=TARGET if need<=avail else (avail-base-pu[0]-pd[-1])/(n-1)
        y=Y1-EDGE-pu[0]+phases[ci]
        for k,ii in enumerate(seq):
            if k>0:y-=(gs[k-1]+gs[k]+g)
            yp[ii]=y
    return yp

def feas(yp,ci):
    seq=cols[ci]
    for k in range(len(seq)-1):
        a,b=seq[k],seq[k+1]
        if yp[a]-yp[b] < half[des_list[a]]+half[des_list[b]]+7:return False
    return True

best=(1e9,None,None)
random.seed(23)
for restart in range(25):
    phases=[0.0 if len(cols[ci])==4 else -random.uniform(0,600) for ci in range(9)]
    yp=pack(phases);cur=sum(viols(yp))
    for sw in range(25):
        imp=False
        for i in range(N):
            ci=next(k for k,seq in enumerate(cols) if i in seq)
            old=yp[i]
            for delta in [4,-4,12,-12,28,-28,55,-55,100,-100,180,-180,300,-300]:
                yp[i]=old+delta
                if not feas(yp,ci):yp[i]=old;continue
                v=sum(viols(yp))
                if v<cur:cur=v;old=yp[i];imp=True
                else:yp[i]=old
        if cur==0:break
        if not imp and sw>4:break
    det=viols(yp);tot=sum(det)
    print('restart',restart,'total',tot,'detail',det,'phases',[round(x) for x in phases],flush=True)
    if tot<best[0]:best=(tot,yp.copy(),det,list(phases))
    if best[0]==0:break

print('BEST',best[0],best[2])
yp=best[1]
layout={}
for ci,seq in enumerate(cols):
    for k in seq:
        d=des_list[k]
        layout[d]={'x':round(float(xpos[k]),2),'y':round(float(yp[k]),2),'rot':90,'layer':1}
json.dump(layout,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
json.dump({'cols':[[des_list[i] for i in c] for c in cols],'colx':colx.tolist(),'detail':best[2],'phases':best[3]},
          open(ROOT+'/scratch_b063_redo2/construct3_debug.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT)
