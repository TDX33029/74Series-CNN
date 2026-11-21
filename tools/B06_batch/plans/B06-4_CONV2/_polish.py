#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""爬山后处理: 从近似解出发, 反复把违规芯片移到能降viol的位置, 直到零违规。"""
import json,re,math,collections,random,sys
import numpy as np
ROOT=r'D:/Document/tempPrj/74Series-CNN'
LAY=ROOT+'/tools/B06_batch/plans/B06-4_CONV2/layout.json'
ns={};exec(open(ROOT+'/tools/B06_batch/plans/B06-4_CONV2/_sa6.py',encoding='utf-8').read().split('random.seed')[0],ns)
viol=ns['viol'];chips=ns['chips'];N=ns['N'];HW=ns['HW'];VH=ns['VH'];HX=ns['HX'];HY=ns['HY']
po90=ns['po90'];po0=ns['po0'];pad_owner=ns['pad_owner'];netcode=ns['netcode']
X0,X1=ns['X0'],ns['X1'];BY0,BY1=ns['BY0'],ns['BY1'];EDGE=ns['EDGE'];CLEAR=ns['CLEAR']
PAD=[np.array([[a,b,r] for a,b,r,n in po90[i]]) for i in range(N)]
PAD0=[np.array([[a,b,r] for a,b,r,n in po0[i]]) for i in range(N)]
NC=[np.array([netcode[t] for t in np.where(pad_owner==i)[0]]) for i in range(N)]

lay=json.load(open(LAY,encoding='utf-8'))
P=np.array([[lay[d]['x'],lay[d]['y']] for d in chips],float)
R=np.array([0 if lay[d]['rot']==90 else 1 for d in chips],int)
name2i={d:i for i,d in enumerate(chips)}
print('初始 viol=',viol(P,R),flush=True)

def chip_ok(i,x,y,rot):
    """检查芯片i在(x,y,rot)与所有其他芯片+越界是否OK。"""
    hw=HW[i,rot];vh=VH[i,rot]
    if x-hw<X0+EDGE or x+hw>X1-EDGE or y-vh<BY0+EDGE or y+vh>BY1-EDGE:return False
    hxi=HX[i,rot];hyi=HY[i,rot]
    pa=PAD0[i] if rot==1 else PAD[i]
    npi=NC[i];px_i=x+pa[:,0];py_i=y+pa[:,1]
    for k in range(N):
        if k==i:continue
        dx=abs(P[k,0]-x);dy=abs(P[k,1]-y)
        ox=hxi+HX[k,R[k]]-dx;oy=hyi+HY[k,R[k]]-dy
        if ox>0 and oy>0 and ox*oy>4:return False
        if dx>hw+HW[k,R[k]]+CLEAR or dy>vh+VH[k,R[k]]+CLEAR:continue
        pk=PAD0[k] if R[k]==1 else PAD[k]
        ddx=px_i[:,None]-(P[k,0]+pk[:,0][None,:]);ddy=py_i[:,None]-(P[k,1]+pk[:,1][None,:])
        dist=np.sqrt(ddx*ddx+ddy*ddy)
        lim=pa[:,2][:,None]+pk[:,2][None,:]+CLEAR
        same=(npi[:,None]==NC[k][None,:])&(npi[:,None]>0)
        if np.any((dist<lim)&(~same)):return False
    return True

random.seed(20261122)
for rnd in range(30):
    v,D=viol(P,R,True)
    if v==0:break
    badset=set()
    for rec in D:
        for t in rec:
            if isinstance(t,str) and t in name2i:badset.add(t)
    # 逐个尝试移动违规芯片
    moved=False
    for d in sorted(badset,key=lambda dd:-ns['L'][name2i[dd]]):
        i=name2i[d]
        best=None;bestscore=1e18
        ox,oy=P[i]
        for rot in (0,1):
            hw=HW[i,rot];vh=VH[i,rot]
            for gx in range(int(X0+EDGE+hw),int(X1-EDGE-hw)+1,60):
                for gy in range(int(BY0+EDGE+vh),int(BY1-EDGE-vh)+1,60):
                    if abs(gx-ox)<30 and abs(gy-oy)<30 and rot==R[i]:continue
                    if chip_ok(i,gx,gy,rot):
                        score=(gx-ox)**2+(gy-oy)**2+(0 if rot==R[i] else 200000)
                        if score<bestscore:bestscore=score;best=(gx,gy,rot)
        if best:
            P[i]=[best[0],best[1]];R[i]=best[2]
            print(f'  移动 {d}->({best[0]},{best[1]}) rot{best[2]}, viol={viol(P,R)}',flush=True)
            moved=True
    if not moved:
        print('  无单芯片可移动改善',flush=True);break
    print(f'轮{rnd}: viol={viol(P,R)}',flush=True)

print('\n最终 viol=',viol(P,R),flush=True)
if viol(P,R):
    for dd in viol(P,R,True)[1][:20]:print('  REMAIN',dd)
out={}
for i,d in enumerate(chips):
    out[d]=dict(x=round(float(P[i,0]),1),y=round(float(P[i,1]),1),
                rot=0 if R[i]==1 else 90,layer=ns['comps'][d].get('layer',1))
json.dump(out,open(LAY,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('写出',LAY)
