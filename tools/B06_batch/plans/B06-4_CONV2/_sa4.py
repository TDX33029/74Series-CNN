#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""numpy向量化模拟退火: 从原板出发, x/y自由 + rot∈{0,90}翻转; 目标零违规+间隙>=8。"""
import json, re, math, collections, random, sys
import numpy as np

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/B06_batch/data/B06-4_CONV2_board.json'
OUT = ROOT + '/tools/B06_batch/plans/B06-4_CONV2/layout.json'
board = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in board['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()
BY0,BY1=-3228.3465,0.0
XMAX=3400.0   # 避开背面SMD带 x3540+
EDGE=11.8; CLEAR=6.0

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (800,254)

def po_for(c,rot):
    po=[(p['x']-c['x'],p['y']-c['y'],
         max(p['pad'][1],p['pad'][2])/2 if len(p.get('pad') or [])>=3 else 31.5,
         p['net'] or '') for p in c['pins']]
    if rot==0: po=[(-b,a,r,n) for a,b,r,n in po]
    return po

chips=[d for d in comps if d.startswith('U')]
N=len(chips); idx={d:i for i,d in enumerate(chips)}
BASE={} # d -> (L,W,po90,po0,nets)
for d in chips:
    L,W=fpLW(comps[d]['fp'])
    nets=set(p['net'] for p in comps[d]['pins'] if p['net'] and norm(p['net']) not in SKIP)
    BASE[d]=(L,W,po_for(comps[d],90),po_for(comps[d],0),nets)

# 预计算 rot=90/0 的 hx,hy,hw,vh 与 pad数值
AX=np.zeros((N,2)); AY=np.zeros((N,2))  # [:,0]=rot90 [:,1]=rot0
HW=np.zeros((N,2)); VH=np.zeros((N,2))
PAD=[None]*N; PAD0=[None]*N
for i,d in enumerate(chips):
    L,W,po90,po0,nets=BASE[d]
    for r,po,arr in ((0,po90,0),(1,po0,1)):
        hy=L/2 if r==0 else W/2
        hx=W/2 if r==0 else L/2
        AY[i,arr]=hy; AX[i,arr]=hx
        HW[i,arr]=max(abs(a)+rr for a,b,rr,n in po)
        VH[i,arr]=max(abs(b)+rr for a,b,rr,n in po)
    PAD[i]=np.array([[a,b,rr] for a,b,rr,n in po90])
    PAD0[i]=np.array([[a,b,rr] for a,b,rr,n in po0])

# 连接权重
uw=collections.Counter();n2u=collections.defaultdict(set)
for d in chips:
    for n in BASE[d][4]:n2u[n].add(d)
for n,us in n2u.items():
    us=sorted(us)
    for i in range(len(us)):
        for k in range(i+1,len(us)):uw[(us[i],us[k])]+=1

def viol(P,R,detail=False):
    v=0;D=[]
    hx=AX[np.arange(N),R];hy=AY[np.arange(N),R]
    hw=HW[np.arange(N),R];vh=VH[np.arange(N),R]
    for i in range(N):
        x,y=P[i]
        if x-hw[i]<EDGE-0.01 or x+hw[i]>XMAX+0.01 or y-vh[i]<BY0+EDGE-0.01 or y+vh[i]>BY1-EDGE+0.01:
            v+=1;D.append((chips[i],'edge'))
    for i in range(N):
        pi=P[i];hi=PAD0[i] if R[i]==1 else PAD[i]
        ni=BASE[chips[i]][4]
        for k in range(i+1,N):
            dx=abs(P[k,0]-pi[0]);dy=abs(P[k,1]-pi[1])
            ox=hx[i]+hx[k]-dx;oy=hy[i]+hy[k]-dy
            if ox>0 and oy>0 and ox*oy>4:
                v+=1;D.append((chips[i],chips[k],'body',round(ox*oy)));continue
            if dx>hw[i]+hw[k]+CLEAR or dy>vh[i]+vh[k]+CLEAR:continue
            if ni&BASE[chips[k]][4]:continue
            pk=PAD0[k] if R[k]==1 else PAD[k]
            ddx=(P[i,0]+hi[:,0][:,None])-(P[k,0]+pk[:,0][None,:])
            ddy=(P[i,1]+hi[:,1][:,None])-(P[k,1]+pk[:,1][None,:])
            if np.any(ddx*ddx+ddy*ddy<(hi[:,2][:,None]+pk[:,2][None,:]+CLEAR)**2):
                v+=1;D.append((chips[i],chips[k],'pad'))
    return (v,D) if detail else v

# 起点: 原板坐标, rot原样
P=np.array([[float(comps[d]['x']),float(comps[d]['y'])] for d in chips])
R=np.array([0 if int(comps[d].get('rot',0))%180==90 else 1 for d in chips])
print('原板违规=',viol(P,R))
random.seed(20260821)
# 退火
PW=100.0
def cost(P,R): return viol(P,R)*PW
curP=P.copy();curR=R.copy();curc=cost(curP,curR)
bestP=curP.copy();bestR=curR.copy();bestv=viol(curP,curR)
ITERS=300000;T0=500.0;TE=0.5
for it in range(ITERS):
    T=T0*(TE/T0)**(it/ITERS)
    nP=curP.copy();nR=curR.copy()
    i=random.randrange(N)
    op=random.random()
    if op<0.45:
        nP[i,0]+=random.gauss(0,50);nP[i,1]+=random.gauss(0,50)
    elif op<0.7:
        nP[i,0]+=random.uniform(-200,200);nP[i,1]+=random.uniform(-200,200)
    elif op<0.85:
        nR[i]=1-nR[i]   # 翻转rot
    else:
        # 列锚点跳转
        nP[i,0]=random.choice([450,865,1265,1668,2085,2513,3078])+random.uniform(-30,30)
        nP[i,1]=random.uniform(-3000,-200)
    # clamp
    hw=HW[i,nR[i]];vh=VH[i,nR[i]]
    nP[i,0]=min(XMAX-hw,max(EDGE+hw,nP[i,0]))
    nP[i,1]=min(BY1-EDGE-vh,max(BY0+EDGE+vh,nP[i,1]))
    nc=cost(nP,nR)
    if nc<curc or random.random()<math.exp(min(0,(curc-nc)/T)):
        curP,curR,curc=nP,nR,nc
        nv=viol(nP,nR)
        if nv<bestv:
            bestv=nv;bestP=nP.copy();bestR=nR.copy()
            print(f'it{it}: 新最优违规={bestv}')
    if bestv==0:break

print('\n最终 best_viol=',bestv)
if bestv:
    for dd in viol(bestP,bestR,True)[1][:30]:print('  ',dd)
out={}
for i,d in enumerate(chips):
    out[d]=dict(x=round(float(bestP[i,0]),1),y=round(float(bestP[i,1]),1),
                rot=90 if bestR[i]==0 else 0, layer=comps[d].get('layer',1))
json.dump(out,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('写出',OUT)
