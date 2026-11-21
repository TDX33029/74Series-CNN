#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""定向后处理: 加载近似解, 对残留违规芯片在板内网格搜索最优位置/rot, 消到零违规。"""
import json,re,math,collections,random,sys
import numpy as np

ROOT=r'D:/Document/tempPrj/74Series-CNN'
BOARD=ROOT+'/tools/B06_batch/data/B06-4_CONV2_board.json'
LAY=ROOT+'/tools/B06_batch/plans/B06-4_CONV2/layout.json'
OUT=LAY
src=open(ROOT+'/tools/B06_batch/plans/B06-4_CONV2/_sa6.py',encoding='utf-8').read()
cut=src.index('random.seed')  # 只取到函数/数据定义, 不含退火循环
ns={};exec(src[:cut],ns)
viol=ns['viol'];chips=ns['chips'];N=ns['N'];HW=ns['HW'];VH=ns['VH']
X0,X1=ns['X0'],ns['X1'];BY0,BY1=ns['BY0'],ns['BY1'];EDGE=ns['EDGE']

lay=json.load(open(LAY,encoding='utf-8'))
P=np.array([[lay[d]['x'],lay[d]['y']] for d in chips],dtype=float)
R=np.array([0 if lay[d]['rot']==90 else 1 for d in chips],dtype=int)
print('加载解 viol=',viol(P,R),flush=True)
if viol(P,R)==0:
    print('已零违规, 无需修复');sys.exit(0)

# 找残留违规的芯片
v,D=viol(P,R,True)
badset=set()
for rec in D:
    for t in rec:
        if isinstance(t,str) and t.startswith('U'):badset.add(t)
print('违规芯片:',badset,flush=True)
targets=sorted(badset,key=lambda d:-ns['L'][chips.index(d)])  # 大芯片优先
# 逐个修复
for target in targets:
    i=chips.index(target)
    if viol(P,R)==0:break
    best=None;bestv=viol(P,R)
    for rot in (0,1):
        hw=HW[i,rot];vh=VH[i,rot]
        for gx in range(300,3901,80):
            for gy in range(-3000,-199,80):
                if gx-hw<X0+EDGE or gx+hw>X1-EDGE or gy-vh<BY0+EDGE or gy+vh>BY1-EDGE:continue
                P[i]=[gx,gy];R[i]=rot
                vv=viol(P,R)
                if vv<bestv:bestv=vv;best=(gx,gy,rot)
    if best:
        gx,gy,rot=best;P[i]=[gx,gy];R[i]=rot
        print(f'{target} -> ({gx},{gy}) rot={rot}  viol={bestv}',flush=True)
    P[i]=[min(X1-EDGE-HW[i,R[i]],max(X0+EDGE+HW[i,R[i]],P[i,0])),
          min(BY1-EDGE-VH[i,R[i]],max(BY0+EDGE+VH[i,R[i]],P[i,1]))]

print('\n修复后 viol=',viol(P,R),flush=True)
if viol(P,R):
    for dd in viol(P,R,True)[1][:20]:print('  REMAIN',dd)
# 微调: 对所有芯片做小范围下降
if viol(P,R):
    random.seed(1)
    for it in range(20000):
        i=random.randrange(N);rot=R[i]
        nP=P[i].copy();nP[0]+=random.gauss(0,30);nP[1]+=random.gauss(0,30)
        hw=HW[i,rot];vh=VH[i,rot]
        nP[0]=min(X1-EDGE-hw,max(X0+EDGE+hw,nP[0]));nP[1]=min(BY1-EDGE-vh,max(BY0+EDGE+vh,nP[1]))
        old=P[i].copy();P[i]=nP
        if viol(P,R)>viol(np.where(np.arange(N)[:,None]==i,old,P),R):
            P[i]=old
        if viol(P,R)==0:break
print('最终 viol=',viol(P,R),flush=True)
out={}
for i,d in enumerate(chips):
    out[d]=dict(x=round(float(P[i,0]),1),y=round(float(P[i,1]),1),
                rot=0 if R[i]==1 else 90,layer=ns['comps'][d].get('layer',1))
json.dump(out,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('写出',OUT)
