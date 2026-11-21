#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""U 布局搜索：在8列内为24片U找 x/y，使 strict_check 违规=0。
变量：列顺序(bin排列)、列x、每列y相位。目标=同层焊盘冲突+本体重叠+越界+异层重叠。
纯离线。"""
import json, sys, re, math, random

BOARD = sys.argv[1]
b = json.load(open(BOARD, encoding='utf-8'))
md = {c['des']: c for c in b['comps']}

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

CH = {}
for des, c in md.items():
    if not des.startswith('U'): continue
    L, W = fpLW(c['fp'])
    pads = []
    for p in c['pins']:
        pa = p.get('pad') or []
        r = max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5
        pads.append((p['x']-c['x'], p['y']-c['y'], r, p.get('net') or ''))
    CH[des] = {'L': L, 'W': W, 'pads': pads}

J = [c for c in b['comps'] if c['des'].startswith('J') and not c['des'].startswith('LED')][0]
JP = []
for p in J['pins']:
    pa = p.get('pad') or []
    r = max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
    JP.append((p['x'],p['y'],r,p.get('net') or ''))

# 背面 SMD 带 (R_L/R_R/Q/RP) 用于异层检查
SMD = []  # (x,y,r,net)
RX = {'R_L':3467.0,'R_R':3603.0,'Q':3535.0,'RP':3535.0}
def smd_pads(cx, des, kind):
    c = md[des]
    for p in c['pins']:
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        # rot=90: (dx,dy)->(-dy,dx)
        SMD.append((cx - (p['y']-c['y']), 0 + (p['x']-c['x']), r, p.get('net') or ''))

CLEAR=6.5
def col_chips(order, top):
    out=[]; y=top
    for i,d in enumerate(order):
        L=CH[d]['L']
        if i>0:
            Lp=CH[order[i-1]]['L']
            gap = 8.0 if len(order)>=4 else (14.0 if (L>=950 or Lp>=950) else 12.0)
            y -= (Lp/2+L/2+gap)
        out.append((d,y))
    return out

def pads_of(chips, x):
    out=[]
    for d,y in chips:
        for dx,dy,r,net in CH[d]['pads']:
            out.append((x-dy, y+dx, r, net, d))
    return out

def evaluate(xs, bins, phases):
    cols=[col_chips(bins[i], -20.0-phases[i]-CH[bins[i][0]]['L']/2) for i in range(8)]
    allp=[pads_of(cols[i], xs[i]) for i in range(8)]
    score=0
    # 相邻列同层焊盘
    for i in range(8):
        for j in range(i+1,8):
            if xs[j]-xs[i] > 750: continue
            for a in allp[i]:
                for c in allp[j]:
                    if a[3] and c[3] and a[3]==c[3]: continue
                    g=math.hypot(a[0]-c[0],a[1]-c[1])-a[2]-c[2]
                    if g<CLEAR: score += (CLEAR-g)
    # J
    for i in range(8):
        if xs[i]>600: continue
        for a in allp[i]:
            for jx,jy,jr,jn in JP:
                if a[3] and jn and a[3]==jn: continue
                g=math.hypot(a[0]-jx,a[1]-jy)-a[2]-jr
                if g<CLEAR: score += (CLEAR-g)
    # 本体(相邻列)
    for i in range(8):
        for j in range(i+1,8):
            if xs[j]-xs[i]>800: continue
            for d,y in cols[i]:
                ax0,ax1=xs[i]-CH[d]['W']/2,xs[i]+CH[d]['W']/2
                ay0,ay1=y-CH[d]['L']/2,y+CH[d]['L']/2
                for e,ey in cols[j]:
                    bx0,bx1=xs[j]-CH[e]['W']/2,xs[j]+CH[e]['W']/2
                    by0,by1=ey-CH[e]['L']/2,ey+CH[e]['L']/2
                    ox=min(ax1,bx1)-max(ax0,bx0); oy=min(ay1,by1)-max(ay0,by0)
                    if ox>0 and oy>0: score += 1000+ox*oy
    # 越界(y)
    for i in range(8):
        for a in allp[i]:
            if a[1]+a[2]>-11.8: score += 500+(a[1]+a[2])
            if a[1]-a[2]<-3228+11.8: score += 500+(-3228+11.8-(a[1]-a[2]))
    # 异层 vs R/Q 带 (真实重叠)
    for i in range(8):
        if xs[i]<3100: continue
        for a in allp[i]:
            for sx,sy,sr,sn in SMD:
                if a[3] and sn and a[3]==sn: continue
                g=math.hypot(a[0]-sx,a[1]-sy)-a[2]-sr
                if g<0: score += 500-g
    return score, cols

# 预置 SMD：按最终配对每 y 三个 R + Q + RP（仅 x 重要，y 遍历 LED y）
ledys=[]
for k in range(21):
    if k<11: ledys.append(-560-122*k)
    elif k<20: ledys.append(-1780-192-122*(k-11))
    else: ledys.append(-3140)
SMD=[]
for yy in ledys[:20]:
    SMD += [(3467.0,yy,11.15,'sig'),(3603.0,yy,11.15,'vled'),(3535.0,yy,19.7,'q')]
SMD += [(3535.0,-3140.0,11.15,'rp')]

# bins (first-fit decreasing)
us=sorted([(d,CH[d]['L']) for d in CH],key=lambda t:-t[1])
CAP=3204
bins=[[] for _ in range(8)]
for d,l in us:
    for bb in bins:
        if sum(CH[x]['L'] for x in bb)+max(0,len(bb)-1)*8+l<=CAP:
            bb.append(d);break

import os
_seedp='tools/B08_batch/_work/b083_u_opt_seed.json'
if os.path.exists(_seedp):
    _sd=json.load(open(_seedp))
    SEED=(_sd['xs'],_sd['bins'],_sd['phases'])
else: SEED=None
random.seed(20261121)
best=None
for restart in range(40):
    order=bins[:]
    random.shuffle(order)
    # x: 均匀起点 + 扰动
    if SEED and restart==0:
        xs=list(SEED[0]); order=list(SEED[1]); ph=list(SEED[2])
    else:
        xs=[375.0]
        for i in range(1,8):
            xs.append(xs[-1]+random.uniform(360,560))
    if xs[-1]>3263:
        continue
    ph=[random.uniform(0,100) for _ in range(8)]
    sc,_=evaluate(xs,order,ph)
    for it in range(6000):
        T=max(0.01, 4.0*(1-it/6000))
        typ=random.random()
        if typ<0.35:
            k=random.randrange(8)
            nv=ph[k]+random.gauss(0,8); nv%=100
            old=ph[k]; ph[k]=nv
            ns,_=evaluate(xs,order,ph)
            if ns<sc or random.random()<math.exp(-(ns-sc)/T): sc=ns
            else: ph[k]=old
        elif typ<0.60:
            k=random.randrange(1,8)
            nv=xs[k]+random.gauss(0,12)
            # 保证不越界且单调
            if nv<=xs[k-1]+300 or (k<7 and nv>=xs[k+1]-300) or (k==7 and nv>3263): continue
            old=xs[k]; xs[k]=nv
            ns,_=evaluate(xs,order,ph)
            if ns<sc or random.random()<math.exp(-(ns-sc)/T): sc=ns
            else: xs[k]=old
        else:
            i,j=random.sample(range(8),2)
            order[i],order[j]=order[j],order[i]
            ns,_=evaluate(xs,order,ph)
            if ns<sc or random.random()<math.exp(-(ns-sc)/T): sc=ns
            else: order[i],order[j]=order[j],order[i]
    if best is None or sc<best[0]:
        best=(sc,xs[:],order[:],ph[:])
        print(f'restart {restart}: best={sc:.2f} xs={[round(x) for x in xs]}',flush=True)
    if sc<0.001:
        break

sc,xs,order,ph=best
print('\nFINAL score',sc)
print('xs',[round(x,1) for x in xs])
print('bins',order)
print('phases',[round(p,1) for p in ph])
_,cols=evaluate(xs,order,ph)
for i in range(8):
    print('col',round(xs[i],1),[(d,round(y,1)) for d,y in cols[i]])
json.dump({'xs':xs,'bins':order,'phases':ph,'score':sc},open(sys.argv[2],'w'))
