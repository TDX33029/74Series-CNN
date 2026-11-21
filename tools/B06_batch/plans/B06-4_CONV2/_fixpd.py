#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为U8133在完整约束下找合法新位置(固定其他24片含U8132)。"""
import json,math,random
import numpy as np
ROOT=r'D:/Document/tempPrj/74Series-CNN'
# exec _full.py 到 name2i 前(含数据/chip_ok/P/R从当前layout)
src=open(ROOT+'/tools/B06_batch/plans/B06-4_CONV2/_full.py',encoding='utf-8').read()
ns={};exec(src[:src.index('name2i=')],ns)
chip_ok=ns['chip_ok'];viol=ns['viol'];chips=ns['chips'];N=ns['N']
HW=ns['HW'];VH=ns['VH'];P=ns['P'];R=ns['R'];X0,X1=ns['X0'],ns['X1'];BY0,BY1=ns['BY0'],ns['BY1'];EDGE=ns['EDGE']
print('起点 viol=',viol(P,R),flush=True)
i=chips.index('U8133')
ox,oy=P[i]
best=None;bestsc=1e18;found=0
for rot in (0,1):
    hw=HW[i,rot];vh=VH[i,rot]
    for gx in range(int(X0+EDGE+hw),int(X1-EDGE-hw)+1,25):
        for gy in range(int(BY0+EDGE+vh),int(BY1-EDGE-vh)+1,25):
            if abs(gx-ox)<20 and abs(gy-oy)<20 and rot==R[i]:continue
            if chip_ok(i,gx,gy,rot):
                found+=1
                sc=(gx-ox)**2+(gy-oy)**2+(0 if rot==R[i] else 50000)
                if sc<bestsc:bestsc=sc;best=(gx,gy,rot)
print(f'合法候选数={found}',flush=True)
if best:
    P[i]=[best[0],best[1]];R[i]=best[2]
    print(f'U8133 -> ({best[0]},{best[1]}) rot{best[2]}, viol={viol(P,R)}',flush=True)
else:
    print('无合法位置',flush=True)
print('最终 viol=',viol(P,R),flush=True)
if viol(P,R):
    for dd in viol(P,R,True)[1][:20]:print('  REMAIN',dd)
out={}
for i2,d in enumerate(chips):
    out[d]=dict(x=round(float(P[i2,0]),1),y=round(float(P[i2,1]),1),
                rot=0 if R[i2]==1 else 90,layer=ns['comps'][d].get('layer',1))
json.dump(out,open(ROOT+'/tools/B06_batch/plans/B06-4_CONV2/layout.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('写出')
