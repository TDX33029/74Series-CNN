#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""专门重放U8132/U8133两片PDIP-28: 固定其他片, 网格搜索两个合法位置/rot。"""
import json,re,math,collections,random,sys
import numpy as np

ROOT=r'D:/Document/tempPrj/74Series-CNN'
LAY=ROOT+'/tools/B06_batch/plans/B06-4_CONV2/layout.json'
ns={};exec(open(ROOT+'/tools/B06_batch/plans/B06-4_CONV2/_sa6.py',encoding='utf-8').read().split('random.seed')[0],ns)
viol=ns['viol'];chips=ns['chips'];N=ns['N'];HW=ns['HW'];VH=ns['VH'];HX=ns['HX'];HY=ns['HY']
po90=ns['po90'];po0=ns['po0'];pad_owner=ns['pad_owner'];netcode=ns['netcode']
X0,X1=ns['X0'],ns['X1'];BY0,BY1=ns['BY0'],ns['BY1'];EDGE=ns['EDGE'];CLEAR=ns['CLEAR']
# 每片pad数组(偏移x,y,r) 与 netcode
PAD=[np.array([[a,b,r] for a,b,r,n in po90[i]]) for i in range(N)]
PAD0=[np.array([[a,b,r] for a,b,r,n in po0[i]]) for i in range(N)]
NC=[np.array([netcode[t] for t in np.where(pad_owner==i)[0]]) for i in range(N)]

lay=json.load(open(LAY,encoding='utf-8'))
P=np.array([[lay[d]['x'],lay[d]['y']] for d in chips],float)
R=np.array([0 if lay[d]['rot']==90 else 1 for d in chips],int)
print('初始 viol=',viol(P,R),flush=True)
iA=chips.index('U8132');iB=chips.index('U8133')
others=[i for i in range(N) if i not in (iA,iB)]

def chip_ok(i,x,y,rot,check_list):
    """检查芯片i在(x,y,rot)是否与check_list中芯片冲突+越界。返回bool。"""
    hw=HW[i,rot];vh=VH[i,rot]
    if x-hw<X0+EDGE or x+hw>X1-EDGE or y-vh<BY0+EDGE or y+vh>BY1-EDGE:return False
    hxi=HX[i,rot];hyi=HY[i,rot]
    pa=PAD0[i] if rot==1 else PAD[i]
    npi=NC[i]
    px_i=x+pa[:,0];py_i=y+pa[:,1]
    for k in check_list:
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

def pair_ok(posA,posB):
    """两片彼此冲突?"""
    xA,yA,rA=posA;xB,yB,rB=posB
    dx=abs(xB-xA);dy=abs(yB-yA)
    ox=HX[iA,rA]+HX[iB,rB]-dx;oy=HY[iA,rA]+HY[iB,rB]-dy
    if ox>0 and oy>0 and ox*oy>4:return False
    pa=PAD0[iA] if rA==1 else PAD[iA];pb=PAD0[iB] if rB==1 else PAD[iB]
    if dx>HW[iA,rA]+HW[iB,rB]+CLEAR or dy>VH[iA,rA]+VH[iB,rB]+CLEAR:return True
    ddx=(xA+pa[:,0][:,None])-(xB+pb[:,0][None,:]);ddy=(yA+pa[:,1][:,None])-(yB+pb[:,1][None,:])
    dist=np.sqrt(ddx*ddx+ddy*ddy)
    lim=pa[:,2][:,None]+pb[:,2][None,:]+CLEAR
    na=NC[iA];nb=NC[iB]
    same=(na[:,None]==nb[None,:])&(na[:,None]>0)
    return not np.any((dist<lim)&(~same))

# 为每片生成合法候选(与其他23片)
def candidates(i):
    out=[]
    for rot in (0,1):
        hw=HW[i,rot];vh=VH[i,rot]
        for gx in range(int(X0+EDGE+hw),int(X1-EDGE-hw)+1,50):
            for gy in range(int(BY0+EDGE+vh),int(BY1-EDGE-vh)+1,50):
                if chip_ok(i,gx,gy,rot,others):
                    out.append((gx,gy,rot))
    return out
candA=candidates(iA);candB=candidates(iB)
print(f'候选 A={len(candA)} B={len(candB)}',flush=True)
# 限制候选数: 按离原位距离取前400
origA=P[iA].copy();origB=P[iB].copy()
candA.sort(key=lambda c:(c[0]-origA[0])**2+(c[1]-origA[1])**2);candA=candA[:400]
candB.sort(key=lambda c:(c[0]-origB[0])**2+(c[1]-origB[1])**2);candB=candB[:400]
print(f'缩减后 A={len(candA)} B={len(candB)}',flush=True)
# 找互不冲突且尽量靠近原位的组合
best=None;bestscore=1e18
for a in candA:
    for b in candB:
        if pair_ok(a,b):
            score=(a[0]-origA[0])**2+(a[1]-origA[1])**2+(b[0]-origB[0])**2+(b[1]-origB[1])**2
            if score<bestscore:bestscore=score;best=(a,b)
if best is None:
    print('无可行组合');sys.exit(1)
a,b=best
print(f'采用 A={a} B={b} score={bestscore:.0f}',flush=True)
P[iA]=[a[0],a[1]];R[iA]=a[2]
P[iB]=[b[0],b[1]];R[iB]=b[2]
print('重放后 viol=',viol(P,R),flush=True)
if viol(P,R):
    for dd in viol(P,R,True)[1][:20]:print('  ',dd)
out={}
for i,d in enumerate(chips):
    out[d]=dict(x=round(float(P[i,0]),1),y=round(float(P[i,1]),1),
                rot=0 if R[i]==1 else 90,layer=ns['comps'][d].get('layer',1))
json.dump(out,open(LAY,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('写出',LAY)
