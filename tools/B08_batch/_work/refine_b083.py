#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""局部精修：固定分列/分配，坐标下降搜索每列相位与小幅x，直至 strict 同层冲突=0。"""
import json, sys, re, math

B='tools/B08_batch/data/B08-3_FC1_board.json'
S='tools/B08_batch/_work/b083_u_newseed.json'
O='tools/B08_batch/_work/b083_u_refined.json'
b=json.load(open(B,encoding='utf-8')); md={c['des']:c for c in b['comps']}
opt=json.load(open(S,encoding='utf-8'))
xs=list(opt['xs']); bins=list(opt['bins']); ph=list(opt['phases'])
def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4)
CH={}
allU=[d for bl in bins for d in bl]
for d in allU:
    c=md[d]; L,W=fpLW(c['fp'])
    pads=[(p['x']-c['x'],p['y']-c['y'],max(p['pad'][1],p['pad'][2])/2,p.get('net') or '') for p in c['pins']]
    CH[d]=(L,W,pads)
J=[c for c in b['comps'] if c['des'].startswith('J') and not c['des'].startswith('LED')][0]
JP=[(p['x'],p['y'],max(p['pad'][1],p['pad'][2])/2,p.get('net') or '') for p in J['pins']]
SMD=[]
for k in range(20):
    yy=(-560-122*k) if k<11 else (-1780-192-122*(k-11))
    SMD += [(3467.0,yy,11.15),(3603.0,yy,11.15),(3535.0,yy,19.7)]
SMD += [(3535.0,-3140.0,11.15)]

def chips(i):
    bl=bins[i]; out=[]; y=-20.0-ph[i]-CH[bl[0]][0]/2
    for k,d in enumerate(bl):
        L=CH[d][0]
        if k>0:
            Lp=CH[bl[k-1]][0]; gap=8.0 if len(bl)>=4 else (14.0 if (L>=950 or Lp>=950) else 12.0)
            y-=(Lp/2+L/2+gap)
        out.append((d,y))
    return out
def pads(i,cs):
    out=[]
    for d,y in cs:
        for dx,dy,r,n in CH[d][2]: out.append((xs[i]-dy,y+dx,r,n))
    return out

def viol():
    cs=[chips(i) for i in range(8)]; pp=[pads(i,cs[i]) for i in range(8)]
    v=0; mind=99
    for i in range(8):
        for j in range(i+1,8):
            if xs[j]-xs[i]>800: continue
            for a in pp[i]:
                for c2 in pp[j]:
                    if a[3] and c2[3] and a[3]==c2[3]: continue
                    g=math.hypot(a[0]-c2[0],a[1]-c2[1])-a[2]-c2[2]
                    if g<6.0: v+=1
                    mind=min(mind,g)
    for i in range(8):
        if xs[i]<600: continue
        for a in pp[i]:
            for jx,jy,jr,jn in JP:
                if a[3] and jn and a[3]==jn: continue
                if math.hypot(a[0]-jx,a[1]-jy)-a[2]-jr<6.0: v+=1
    # 异层
    for i in range(8):
        if xs[i]<3100: continue
        for a in pp[i]:
            for sx,sy,sr in SMD:
                if math.hypot(a[0]-sx,a[1]-sy)-a[2]-sr<0: v+=100
    # 本体同层重叠
    for i in range(8):
        for j in range(i+1,8):
            if xs[j]-xs[i]>800: continue
            for d,y in cs[i]:
                W1=CH[d][1]; L1=CH[d][0]
                ax=(xs[i]-W1/2,xs[i]+W1/2,y-L1/2,y+L1/2)
                for e,ey in cs[j]:
                    W2=CH[e][1]; L2=CH[e][0]
                    bx=(xs[j]-W2/2,xs[j]+W2/2,ey-L2/2,ey+L2/2)
                    ox=min(ax[1],bx[1])-max(ax[0],bx[0]); oy=min(ax[3],bx[3])-max(ax[2],bx[2])
                    if ox>0 and oy>0 and ox*oy>4: v+=100
    return v

print('start viol',viol())
for rnd in range(10):
    improved=False
    for i in range(8):
        best=(viol(),ph[i])
        for cand in [p/2 for p in range(200)]:
            ph[i]=cand
            v=viol()
            if v<best[0]: best=(v,cand)
        ph[i]=best[1]
        if best[0]<viol(): improved=True
    cv=viol()
    print(f'round {rnd}: viol={cv} ph={[round(p,1) for p in ph]} xs={[round(x,1) for x in xs]}',flush=True)
    if cv==0: break

json.dump({'xs':xs,'bins':bins,'phases':ph,'viol':viol()},open(O,'w'))
print('FINAL viol',viol())
for i in range(8):
    print('col',round(xs[i],1),[(d,round(y,1)) for d,y in chips(i)])
