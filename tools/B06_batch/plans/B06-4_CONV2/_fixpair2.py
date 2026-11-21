#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""联合重放U8132/U8133: 各生成合法候选(排除彼此), 找互不冲突组合, 使全局viol=0。"""
import json,math,random
import numpy as np
ROOT=r'D:/Document/tempPrj/74Series-CNN'
src=open(ROOT+'/tools/B06_batch/plans/B06-4_CONV2/_full.py',encoding='utf-8').read()
ns={};exec(src[:src.index('name2i=')],ns)
viol=ns['viol'];chips=ns['chips'];N=ns['N']
HX=ns['HX'];HY=ns['HY'];HW=ns['HW'];VH=ns['VH'];PAD=ns['PAD'];PAD0=ns['PAD0']
NETCODE90=ns['NETCODE90'];NETCODE0=ns['NETCODE0']
FP=ns['FP'];FN=ns['FN'];fix_bodies=ns['fix_bodies']
X0,X1=ns['X0'],ns['X1'];BY0,BY1=ns['BY0'],ns['BY1'];EDGE=ns['EDGE'];CLEAR=ns['CLEAR']
BAND_X0,BAND_X1,BAND_Y0,BAND_Y1=ns['BAND_X0'],ns['BAND_X1'],ns['BAND_Y0'],ns['BAND_Y1']
P=ns['P'];R=ns['R']
iA=chips.index('U8019');iB=chips.index('U8141')
SKIP={iA,iB}

def padinfo(i,x,y,rot):
    pa=PAD0[i] if rot==1 else PAD[i]
    nc=NETCODE0[i] if rot==1 else NETCODE90[i]
    return (x+pa[:,0],y+pa[:,1],pa[:,2],nc)

def check_ex(i,x,y,rot):
    """i在(x,y,rot)与除SKIP外所有芯片+固定+带 是否OK。"""
    hw=HW[i,rot];vh=VH[i,rot];hxi=HX[i,rot];hyi=HY[i,rot]
    if x-hw<X0+EDGE or x+hw>X1-EDGE or y-vh<BY0+EDGE or y+vh>BY1-EDGE:return False
    pa=PAD0[i] if rot==1 else PAD[i]
    px=x+pa[:,0];py=y+pa[:,1]
    if np.any((px>=BAND_X0)&(px<=BAND_X1)&(py>=BAND_Y0)&(py<=BAND_Y1)):return False
    nc=NETCODE0[i] if rot==1 else NETCODE90[i]
    for k in range(N):
        if k in SKIP:continue
        dx=abs(P[k,0]-x);dy=abs(P[k,1]-y)
        ox=hxi+HX[k,R[k]]-dx;oy=hyi+HY[k,R[k]]-dy
        if ox>0 and oy>0 and ox*oy>4:return False
        if dx>hw+HW[k,R[k]]+CLEAR or dy>vh+VH[k,R[k]]+CLEAR:continue
        pk=PAD0[k] if R[k]==1 else PAD[k];nk=NETCODE0[k] if R[k]==1 else NETCODE90[k]
        ddx=px[:,None]-(P[k,0]+pk[:,0])[None,:];ddy=py[:,None]-(P[k,1]+pk[:,1])[None,:]
        dist=np.sqrt(ddx*ddx+ddy*ddy);lim=pa[:,2][:,None]+pk[:,2][None,:]+CLEAR
        same=(nc[:,None]==nk[None,:])&(nc[:,None]>0)
        if np.any((dist<lim)&(~same)):return False
    ddx=px[:,None]-FP[:,0][None,:];ddy=py[:,None]-FP[:,1][None,:]
    dist=np.sqrt(ddx*ddx+ddy*ddy);lim=pa[:,2][:,None]+FP[:,2][None,:]+CLEAR
    same=(nc[:,None]==FN[None,:])&(nc[:,None]>0)
    if np.any((dist<lim)&(~same)):return False
    for fbx1,fby1,fbx2,fby2 in fix_bodies:
        ox=min(x+hxi,fbx2)-max(x-hxi,fbx1);oy=min(y+hyi,fby2)-max(y-hyi,fby1)
        if ox>0 and oy>0 and ox*oy>4:return False
    return True

def pair_ok(pa,pb):
    xa,ya,ra=pa;xb,yb,rb=pb
    dx=abs(xb-xa);dy=abs(yb-ya)
    ox=HX[iA,ra]+HX[iB,rb]-dx;oy=HY[iA,ra]+HY[iB,rb]-dy
    if ox>0 and oy>0 and ox*oy>4:return False
    A=padinfo(iA,xa,ya,ra);B=padinfo(iB,xb,yb,rb)
    if dx>HW[iA,ra]+HW[iB,rb]+CLEAR or dy>VH[iA,ra]+VH[iB,rb]+CLEAR:return True
    ddx=A[0][:,None]-B[0][None,:];ddy=A[1][:,None]-B[1][None,:]
    dist=np.sqrt(ddx*ddx+ddy*ddy);lim=A[2][:,None]+B[2][None,:]+CLEAR
    same=(A[3][:,None]==B[3][None,:])&(A[3][:,None]>0)
    return not np.any((dist<lim)&(~same))

def gen(i):
    out=[];orig=P[i].copy()
    for rot in (0,1):
        hw=HW[i,rot];vh=VH[i,rot]
        for gx in range(int(X0+EDGE+hw),int(X1-EDGE-hw)+1,60):
            for gy in range(int(BY0+EDGE+vh),int(BY1-EDGE-vh)+1,60):
                if check_ex(i,gx,gy,rot):
                    out.append((gx,gy,rot,(gx-orig[0])**2+(gy-orig[1])**2))
    out.sort(key=lambda t:t[3])
    return out[:400]
ca=gen(iA);cb=gen(iB)
print(f'候选 A={len(ca)} B={len(cb)}',flush=True)
best=None;bestsc=1e18
for a in ca:
    for b in cb:
        if pair_ok((a[0],a[1],a[2]),(b[0],b[1],b[2])):
            sc=a[3]+b[3]
            if sc<bestsc:bestsc=sc;best=(a,b)
if best:
    a,b=best
    P[iA]=[a[0],a[1]];R[iA]=a[2];P[iB]=[b[0],b[1]];R[iB]=b[2]
    print(f'A={a[:3]} B={b[:3]}',flush=True)
else:
    print('无可行组合',flush=True)
print('viol=',viol(P,R),flush=True)
if viol(P,R):
    for dd in viol(P,R,True)[1][:20]:print('  ',dd)
out={}
for i,d in enumerate(chips):
    out[d]=dict(x=round(float(P[i,0]),1),y=round(float(P[i,1]),1),
                rot=0 if R[i]==1 else 90,layer=ns['comps'][d].get('layer',1))
json.dump(out,open(ROOT+'/tools/B06_batch/plans/B06-4_CONV2/layout.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('写出')
