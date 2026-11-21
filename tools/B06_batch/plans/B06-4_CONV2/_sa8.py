#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""向量化退火, 判据完全复刻strict_check(逐焊盘net/板框/本体), 留余量; 加同列间隙>=8软目标。"""
import json,re,math,collections,random,sys
import numpy as np

ROOT=r'D:/Document/tempPrj/74Series-CNN'
BOARD=ROOT+'/tools/B06_batch/data/B06-4_CONV2_board.json'
OUT=ROOT+'/tools/B06_batch/plans/B06-4_CONV2/layout.json'
board=json.load(open(BOARD,encoding='utf-8'))
comps={c['des']:c for c in board['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()
BY0,BY1=-3228.3465,0.0
X0,X1=0.0,3937.0079
EDGE=12.3; CLEAR=6.4; BGAP=8.0   # 余量(strict:11.8/6.0)

def fpLW(fp):
 m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
 return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4)

def mkpo(c,rot):
 # 原始po对应芯片原始rot; 旋转到目标rot(与make_layout_dump同一矩阵)
 rot_orig=int(c.get('rot',0))%180
 po_orig=[(p['x']-c['x'],p['y']-c['y'],max(p['pad'][1],p['pad'][2])/2,p['net'] or '') for p in c['pins']]
 delta=rot-rot_orig
 t=math.radians(delta);cs=math.cos(t);sn=math.sin(t)
 out=[]
 for a,b,r,n in po_orig:
  na=a*cs+b*sn; nb=-a*sn+b*cs
  out.append((na,nb,r,n))
 return out

chips=[d for d in comps if d.startswith('U')]
N=len(chips)
L=np.zeros(N);W=np.zeros(N)
po90=[None]*N;po0=[None]*N
for i,d in enumerate(chips):
 L[i],W[i]=fpLW(comps[d]['fp'])
 po90[i]=mkpo(comps[d],90);po0[i]=mkpo(comps[d],0)

# 每个rot的 hx,hy,hw,vh
def dims(i,r):
 po=po0[i] if r==1 else po90[i]
 hy=L[i]/2 if r==0 else W[i]/2
 hx=W[i]/2 if r==0 else L[i]/2
 hw=max(abs(a)+rr for a,b,rr,n in po)
 vh=max(abs(b)+rr for a,b,rr,n in po)
 return hx,hy,hw,vh
HX=np.zeros((N,2));HY=np.zeros((N,2));HW=np.zeros((N,2));VH=np.zeros((N,2))
for i in range(N):
 for r in (0,1): HX[i,r],HY[i,r],HW[i,r],VH[i,r]=dims(i,r)

# 全局焊盘数组: 每芯片焊盘数相同? 用变长 -> 组装扁平数组
pad_owner=[];pad_rot0=[];pad_rot1=[];pad_r=[];pad_net=[]
for i in range(N):
 for t,(a,b,rr,n) in enumerate(po90[i]):
  pad_owner.append(i)
  pad_rot0.append((a,b))            # rot90偏移
  a0,b0,_,_=po0[i][t];pad_rot1.append((a0,b0))
  pad_r.append(rr);pad_net.append(n)
pad_owner=np.array(pad_owner);pad_r=np.array(pad_r)
p0=np.array(pad_rot0);p1=np.array(pad_rot1)
M=len(pad_owner)
# net 整数编码(空=0)
netset={}
netcode=np.zeros(M,dtype=int)
for t,n in enumerate(pad_net):
 # 完全对齐strict_check: 用原始net, 空=0; 仅同网络字符串跳过, 不过滤SKIP
 if n:
  if n not in netset:netset[n]=len(netset)+1
  netcode[t]=netset[n]

# 连接权重(软目标)
uw=collections.Counter();n2u=collections.defaultdict(set)
for i in range(N):
 for a,b,rr,n in po90[i]:
  if n and norm(n) not in SKIP:n2u[n].add(chips[i])
for n,us in n2u.items():
 us=sorted(us)
 for a in range(len(us)):
  for b in range(a+1,len(us)):uw[(us[a],us[b])]+=1

def viol(P,R,detail=False):
    """全numpy复刻strict_check。P:(N,2) R:(N,) 0=rot90 1=rot0."""
    v=0;D=[]
    hx=HX[np.arange(N),R];hy=HY[np.arange(N),R]
    hw=HW[np.arange(N),R];vh=VH[np.arange(N),R]
    # 越界
    edge=(P[:,0]-hw<X0+EDGE)|(P[:,0]+hw>min(X1, 3937.0079)-EDGE)|\
         (P[:,1]-vh<BY0+EDGE)|(P[:,1]+vh>BY1-EDGE)
    v+=int(edge.sum())
    if detail:
        for i in np.where(edge)[0]:
            if len(D)<30:D.append((chips[i],'edge',round(P[i,0]),round(P[i,1])))
    # 焊盘全局坐标
    off=np.where(R[pad_owner][:,None]==1, p1, p0)  # (M,2)
    px=P[pad_owner,0]+off[:,0];py=P[pad_owner,1]+off[:,1]
    # 分块算焊盘间隙(避免MxM内存), 逐芯片对
    for i in range(N):
        ci=np.where(pad_owner==i)[0]
        for k in range(i+1,N):
            ck=np.where(pad_owner==k)[0]
            ox=hx[i]+hx[k]-abs(P[k,0]-P[i,0]);oy=hy[i]+hy[k]-abs(P[k,1]-P[i,1])
            if ox>0 and oy>0 and ox*oy>4:
                v+=1
                if detail and len(D)<30:D.append((chips[i],chips[k],'body',round(ox*oy)))
                continue
            # 焊盘剪枝
            if abs(P[k,0]-P[i,0])>hw[i]+hw[k]+CLEAR or abs(P[k,1]-P[i,1])>vh[i]+vh[k]+CLEAR:continue
            ddx=px[ci][:,None]-px[ck][None,:];ddy=py[ci][:,None]-py[ck][None,:]
            dist=np.sqrt(ddx*ddx+ddy*ddy)
            lim=pad_r[ci][:,None]+pad_r[ck][None,:]+CLEAR
            mask=dist<lim
            # net相同跳过
            same=(netcode[ci][:,None]==netcode[ck][None,:])&(netcode[ci][:,None]>0)
            if np.any(mask&(~same)):
                v+=1
                if detail and len(D)<30:D.append((chips[i],chips[k],'pad'))
    return (v,D) if detail else v

# 起点: U8132/U8133 固定rot=0置左侧上下, 其余片放右侧
P=np.array([[float(comps[d]['x']),float(comps[d]['y'])] for d in chips])
R=np.array([1 if int(comps[d].get('rot',0))%180==0 else 0 for d in chips])
FIX={'U8132':(760.0,-700.0),'U8133':(760.0,-2500.0)}
for d,(fx,fy) in FIX.items():
    ii=chips.index(d);R[ii]=1;P[ii]=[fx,fy]
# 其余片若落在左侧(x<1500)则移到右侧列散布
cnt=0
for ii,d in enumerate(chips):
    if d in FIX:continue
    if P[ii,0]<1500:
        P[ii,0]=1600+(cnt%9)*250;P[ii,1]=-300-(cnt//9)*420;cnt+=1
print('原板违规=',viol(P,R),flush=True)

PW=2000.0
def soft(P,R):
    c=0.0
    for (a,b),n in uw.items():
        if n>=5:
            ia,ib=chips.index(a),chips.index(b)
            c+=(abs(P[ia,0]-P[ib,0])+abs(P[ia,1]-P[ib,1]))*n*0.02
    return c
def cost(P,R):return viol(P,R)*PW+soft(P,R)

random.seed(20261121)
curP=P.copy();curR=R.copy();curc=cost(curP,curR)
bestP=curP.copy();bestR=curR.copy();bestv=viol(curP,curR);bestc=curc
ITERS=250000;T0=3000.0;TE=0.5
name2i={d:i for i,d in enumerate(chips)}
FIXI={chips.index(d) for d in FIX}
FREE=[i for i in range(N) if i not in FIXI]
LFREE=np.array([L[i] for i in FREE]);LFREE=LFREE/LFREE.sum()
for it in range(ITERS):
    T=T0*(TE/T0)**(it/ITERS)
    nP=curP.copy();nR=curR.copy()
    directed=False
    if it%15==0:
        vv,DD=viol(curP,curR,True)
        pairs=[(r[0],r[1]) for r in DD if len(r)>=2 and r[0] in name2i and r[1] in name2i]
        pairs=[(a,b) for a,b in pairs if name2i[a] in FREE or name2i[b] in FREE]
        if pairs:
            a,b=random.choice(pairs)
            ia,ib=name2i[a],name2i[b]
            cand=[z for z in (ia,ib) if z in FREE]
            if cand:
                i=random.choice(cand)
                other=ib if i==ia else ia
                if random.random()<0.5:nR[i]=1-nR[i]
                ox,oy=curP[other]
                for _ in range(20):
                    gx=random.uniform(1500,X1-EDGE-300)
                    gy=random.uniform(BY0+EDGE+300,BY1-EDGE-300)
                    if math.hypot(gx-ox,gy-oy)>900:break
                nP[i]=[gx,gy];directed=True
    if not directed:
        if random.random()<0.5:
            i=int(np.random.choice(FREE,p=LFREE))
        else:
            i=random.choice(FREE)
        op=random.random()
        if op<0.40:
            nP[i,0]+=random.gauss(0,45);nP[i,1]+=random.gauss(0,45)
        elif op<0.62:
            nP[i,0]+=random.uniform(-200,200);nP[i,1]+=random.uniform(-200,200)
        elif op<0.82:
            nR[i]=1-nR[i]
            nP[i,0]=random.uniform(1500,3500);nP[i,1]=random.uniform(-3000,-200)
        else:
            nP[i,0]=random.choice([1600,1900,2200,2500,2800,3100,3400,3700])+random.uniform(-40,40)
            nP[i,1]=random.uniform(-3000,-200)
    hw=HW[i,nR[i]];vh=VH[i,nR[i]]
    nP[i,0]=min(X1-EDGE-hw,max(1500+hw,nP[i,0]))   # 限制右侧, 避开固定的PDIP-28
    nP[i,1]=min(BY1-EDGE-vh,max(BY0+EDGE+vh,nP[i,1]))
    nc=cost(nP,nR)
    if nc<curc or random.random()<math.exp(min(0,(curc-nc)/T)):
        curP,curR,curc=nP,nR,nc
        nv=viol(nP,nR)
        if nv<bestv:
            bestv=nv;bestP=nP.copy();bestR=nR.copy()
            print(f'it{it}: viol={bestv}',flush=True)
    if bestv==0:break
print('\n最终best_viol=',bestv,flush=True)
if bestv:
 for dd in viol(bestP,bestR,True)[1][:30]:print(' ',dd)
out={}
for i,d in enumerate(chips):
 out[d]=dict(x=round(float(bestP[i,0]),1),y=round(float(bestP[i,1]),1),
             rot=0 if bestR[i]==1 else 90,layer=comps[d].get('layer',1))
json.dump(out,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('写出',OUT)
