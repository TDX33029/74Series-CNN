#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""完整求解: 判据含 U-U + U-固定对象(LED/J layer1) + 越界; 加异层背面带规避; 爬山+退火。"""
import json,re,math,collections,random,sys
import numpy as np

ROOT=r'D:/Document/tempPrj/74Series-CNN'
BOARD=ROOT+'/tools/B06_batch/data/B06-4_CONV2_board.json'
LAY=ROOT+'/tools/B06_batch/plans/B06-4_CONV2/layout_f4.json'
board=json.load(open(BOARD,encoding='utf-8'))
comps={c['des']:c for c in board['comps']}
BY0,BY1=-3228.3465,0.0;X0,X1=0.0,3937.0079
EDGE=12.0;CLEAR=6.4
# 异层背面SMD带(用户优先级6)
BAND_X0,BAND_X1=3540.0,3845.0;BAND_Y0,BAND_Y1=-3146.0,-566.0

def fpLW(fp):
 m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
 return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
def mkpo(c,rot):
 ro=int(c.get('rot',0))%180
 po=[(p['x']-c['x'],p['y']-c['y'],max(p['pad'][1],p['pad'][2])/2,p['net'] or '') for p in c['pins']]
 t=math.radians(rot-ro);cs=math.cos(t);sn=math.sin(t)
 return [(a*cs+b*sn,-a*sn+b*cs,r,n) for a,b,r,n in po]

chips=[d for d in comps if d.startswith('U')];N=len(chips)
L=np.zeros(N);W=np.zeros(N);po90=[None]*N;po0=[None]*N
for i,d in enumerate(chips):
 L[i],W[i]=fpLW(comps[d]['fp']);po90[i]=mkpo(comps[d],90);po0[i]=mkpo(comps[d],0)
def dims(i,r):
 po=po0[i] if r==1 else po90[i]
 hy=L[i]/2 if r==0 else W[i]/2;hx=W[i]/2 if r==0 else L[i]/2
 return hx,hy,max(abs(a)+rr for a,b,rr,n in po),max(abs(b)+rr for a,b,rr,n in po)
HX=np.zeros((N,2));HY=np.zeros((N,2));HW=np.zeros((N,2));VH=np.zeros((N,2))
for i in range(N):
 for r in (0,1):HX[i,r],HY[i,r],HW[i,r],VH[i,r]=dims(i,r)

# 全局焊盘扁平(仅U)
pad_owner=[];pon=[None]*N
for i in range(N):
 pon[i]=len(pad_owner)
 for t,(a,b,rr,n) in enumerate(po90[i]):pad_owner.append(i)
pad_owner=np.array(pad_owner);M=len(pad_owner)
PAD=[np.array([[a,b,r] for a,b,r,n in po90[i]]) for i in range(N)]
PAD0=[np.array([[a,b,r] for a,b,r,n in po0[i]]) for i in range(N)]
NET90=[[n for a,b,r,n in po90[i]] for i in range(N)]
NET0=[[n for a,b,r,n in po0[i]] for i in range(N)]
NETCODE90=[];NETCODE0=[]
netset={}
def enc(n):
 if not n:return 0
 if n not in netset:netset[n]=len(netset)+1
 return netset[n]
for i in range(N):
 NETCODE90.append(np.array([enc(n) for n in NET90[i]]))
 NETCODE0.append(np.array([enc(n) for n in NET0[i]]))
NC90=np.concatenate(NETCODE90);NC0=np.concatenate(NETCODE0)

# 固定对象 layer1 (LED/J): 焊盘 + 本体
fix_pads=[];fix_bodies=[]
for d,c in comps.items():
 if d.startswith('U'):continue
 if c.get('layer')!=1:continue
 for p in c.get('pins',[]):
  pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
  fix_pads.append((float(p['x']),float(p['y']),r,p.get('net') or ''))
 Lf,Wf=fpLW(c.get('fp'))
 if Lf:
  rot=abs(int(c.get('rot',0)))%180;w,h=(Wf,Lf) if rot==90 else (Lf,Wf)
  fix_bodies.append((c['x']-w/2,c['y']-h/2,c['x']+w/2,c['y']+h/2))
FP=np.array([[x,y,r] for x,y,r,n in fix_pads]);FN=np.array([enc(n) for x,y,r,n in fix_pads])
print(f'固定对象 layer1: pads={len(fix_pads)} bodies={len(fix_bodies)}',flush=True)

def viol(P,R,detail=False,band=True):
    """完整判据: U-U + U-固定 + 越界 + 异层带。"""
    v=0;D=[]
    hx=HX[np.arange(N),R];hy=HY[np.arange(N),R];hw=HW[np.arange(N),R];vh=VH[np.arange(N),R]
    # 越界
    edge=(P[:,0]-hw<X0+EDGE)|(P[:,0]+hw>X1-EDGE)|(P[:,1]-vh<BY0+EDGE)|(P[:,1]+vh>BY1-EDGE)
    v+=int(edge.sum())
    if detail:
        for i in np.where(edge)[0]:
            if len(D)<40:D.append((chips[i],'edge'))
    # 异层带: U焊盘落背面带 -> 违规(优先级6当硬约束)
    if band:
        for i in range(N):
            pa=PAD0[i] if R[i]==1 else PAD[i]
            px=P[i,0]+pa[:,0];py=P[i,1]+pa[:,1]
            if np.any((px>=BAND_X0)&(px<=BAND_X1)&(py>=BAND_Y0)&(py<=BAND_Y1)):
                v+=1
                if detail and len(D)<40:D.append((chips[i],'band'))
    # 逐芯片构造pad坐标
    up=[None]*N
    for i in range(N):
        pa=PAD0[i] if R[i]==1 else PAD[i]
        nc=NETCODE0[i] if R[i]==1 else NETCODE90[i]
        up[i]=(P[i,0]+pa[:,0],P[i,1]+pa[:,1],pa[:,2],nc)
    # U-U
    for i in range(N):
        xi,yi,ri,ni=up[i]
        for k in range(i+1,N):
            dx=abs(P[k,0]-P[i,0]);dy=abs(P[k,1]-P[i,1])
            ox=hx[i]+hx[k]-dx;oy=hy[i]+hy[k]-dy
            if ox>0 and oy>0 and ox*oy>4:
                v+=1
                if detail and len(D)<40:D.append((chips[i],chips[k],'body'))
                continue
            if dx>hw[i]+hw[k]+CLEAR or dy>vh[i]+vh[k]+CLEAR:continue
            xk,yk,rk,nk=up[k]
            ddx=xi[:,None]-xk[None,:];ddy=yi[:,None]-yk[None,:]
            dist=np.sqrt(ddx*ddx+ddy*ddy)
            lim=ri[:,None]+rk[None,:]+CLEAR
            same=(ni[:,None]==nk[None,:])&(ni[:,None]>0)
            if np.any((dist<lim)&(~same)):
                v+=1
                if detail and len(D)<40:D.append((chips[i],chips[k],'pad'))
    # U-固定对象
    for i in range(N):
        xi,yi,ri,ni=up[i]
        # 焊盘
        ddx=xi[:,None]-FP[:,0][None,:];ddy=yi[:,None]-FP[:,1][None,:]
        dist=np.sqrt(ddx*ddx+ddy*ddy)
        lim=ri[:,None]+FP[:,2][None,:]+CLEAR
        same=(ni[:,None]==FN[None,:])&(ni[:,None]>0)
        if np.any((dist<lim)&(~same)):
            v+=1
            if detail and len(D)<40:D.append((chips[i],'fixpad'))
        # 本体
        bx1,bx2=P[i,0]-hx[i],P[i,0]+hx[i];by1,by2=P[i,1]-hy[i],P[i,1]+hy[i]
        for fbx1,fby1,fbx2,fby2 in fix_bodies:
            ox=min(bx2,fbx2)-max(bx1,fbx1);oy=min(by2,fby2)-max(by1,fby1)
            if ox>0 and oy>0 and ox*oy>4:
                v+=1
                if detail and len(D)<40:D.append((chips[i],'fixbody'))
                break
    return (v,D) if detail else v

# 起点: 用当前layout
P=np.array([[comps[d]['x'],comps[d]['y']] for d in chips],float)
R=np.array([0 if int(comps[d].get('rot',0))%180==90 else 1 for d in chips],int)
FIX={'U8132':(700.0,-900.0),'U8133':(2000.0,-2200.0)}
for d,(fx,fy) in FIX.items():
    ii=chips.index(d);R[ii]=0;P[ii]=[fx,fy]
print('起点 viol=',viol(P,R),flush=True)

def chip_ok(i,x,y,rot):
    hw=HW[i,rot];vh=VH[i,rot];hxi=HX[i,rot];hyi=HY[i,rot]
    if x-hw<X0+EDGE or x+hw>X1-EDGE or y-vh<BY0+EDGE or y+vh>BY1-EDGE:return False
    # 异层带
    pa=PAD0[i] if rot==1 else PAD[i]
    px=x+pa[:,0];py=y+pa[:,1]
    if np.any((px>=BAND_X0)&(px<=BAND_X1)&(py>=BAND_Y0)&(py<=BAND_Y1)):return False
    nc=NETCODE0[i] if rot==1 else NETCODE90[i]
    for k in range(N):
        if k==i:continue
        dx=abs(P[k,0]-x);dy=abs(P[k,1]-y)
        ox=hxi+HX[k,R[k]]-dx;oy=hyi+HY[k,R[k]]-dy
        if ox>0 and oy>0 and ox*oy>4:return False
        if dx>hw+HW[k,R[k]]+CLEAR or dy>vh+VH[k,R[k]]+CLEAR:continue
        pk=PAD0[k] if R[k]==1 else PAD[k];nk=NETCODE0[k] if R[k]==1 else NETCODE90[k]
        ddx=(x+pa[:,0])[:,None]-(P[k,0]+pk[:,0])[None,:];ddy=(y+pa[:,1])[:,None]-(P[k,1]+pk[:,1])[None,:]
        dist=np.sqrt(ddx*ddx+ddy*ddy);lim=pa[:,2][:,None]+pk[:,2][None,:]+CLEAR
        same=(nc[:,None]==nk[None,:])&(nc[:,None]>0)
        if np.any((dist<lim)&(~same)):return False
    # 固定
    ddx=(x+pa[:,0])[:,None]-FP[:,0][None,:];ddy=(y+pa[:,1])[:,None]-FP[:,1][None,:]
    dist=np.sqrt(ddx*ddx+ddy*ddy);lim=pa[:,2][:,None]+FP[:,2][None,:]+CLEAR
    same=(nc[:,None]==FN[None,:])&(nc[:,None]>0)
    if np.any((dist<lim)&(~same)):return False
    for fbx1,fby1,fbx2,fby2 in fix_bodies:
        ox=min(x+hxi,fbx2)-max(x-hxi,fbx1);oy=min(y+hyi,fby2)-max(y-hyi,fby1)
        if ox>0 and oy>0 and ox*oy>4:return False
    return True

name2i={d:i for i,d in enumerate(chips)}
random.seed(2026)
FIXI={chips.index(d) for d in FIX}
curP=P.copy();curR=R.copy();curc=viol(curP,curR)*1000.0
bestP=curP.copy();bestR=curR.copy();bestv=viol(curP,curR)
ITERS=300000;T0=2500.0;TE=0.4
for it in range(ITERS):
    T=T0*(TE/T0)**(it/ITERS)
    nP=curP.copy();nR=curR.copy()
    directed=False
    if it%12==0:
        vv,DD=viol(curP,curR,True)
        pairs=[(r[0],r[1]) for r in DD if len(r)>=2 and r[0] in name2i and r[1] in name2i]
        pairs=[(a,b) for a,b in pairs if name2i[a] not in FIXI or name2i[b] not in FIXI]
        if pairs:
            a,b=random.choice(pairs);ia,ib=name2i[a],name2i[b]
            cand=[z for z in (ia,ib) if z not in FIXI]
            if not cand:
                directed=False
            else:
                ii=random.choice(cand)
            other=ib if ii==ia else ia
            if random.random()<0.5:nR[ii]=1-nR[ii]
            ox,oy=curP[other]
            for _ in range(20):
                gx=random.uniform(400,3350);gy=random.uniform(-3000,-200)
                if math.hypot(gx-ox,gy-oy)>900:break
            nP[ii]=[gx,gy];directed=True
    if not directed:
        ii=random.choice([k for k in range(N) if k not in FIXI])
        op=random.random()
        if op<0.4:
            nP[ii,0]+=random.gauss(0,50);nP[ii,1]+=random.gauss(0,50)
        elif op<0.7:
            nR[ii]=1-nR[ii];nP[ii,0]+=random.uniform(-150,150);nP[ii,1]+=random.uniform(-150,150)
        else:
            nP[ii]=[random.uniform(400,3350),random.uniform(-3000,-200)]
    hw=HW[ii,nR[ii]];vh=VH[ii,nR[ii]]
    nP[ii,0]=min(X1-EDGE-hw,max(X0+EDGE+hw,nP[ii,0]))
    nP[ii,1]=min(BY1-EDGE-vh,max(BY0+EDGE+vh,nP[ii,1]))
    nv=viol(nP,nR);nc=nv*1000.0
    if nc<curc or random.random()<math.exp(min(0,(curc-nc)/T)):
        curP,curR,curc=nP,nR,nc
        if nv<bestv:
            bestv=nv;bestP=nP.copy();bestR=nR.copy()
            print(f'it{it}: viol={bestv}',flush=True)
    if bestv==0:break
print('\n最终 viol=',bestv,flush=True)
if bestv:
    for dd in viol(bestP,bestR,True)[1][:30]:print('  ',dd)
out={}
for i,d in enumerate(chips):
    out[d]=dict(x=round(float(bestP[i,0]),1),y=round(float(bestP[i,1]),1),
                rot=0 if bestR[i]==1 else 90,layer=comps[d].get('layer',1))
json.dump(out,open(LAY,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('写出',LAY)
