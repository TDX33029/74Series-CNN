#!/usr/bin/env python3
"""离线 y 拟合：x/rot/layer 固定，只调整 U 中心 y。
把"焊盘中心距 < 阈值"预先化为关于 Δy 的禁止区间，SA 冲突判定 O(log n)。
"""
import json, math, random, sys, re, collections, bisect

BOARD = 'tools/B04_batch/data/B04-2_CONV1_board.json'
OUT = 'tools/B04_batch/plans/B04-2_CONV1/layout.json'

d = json.load(open(BOARD, encoding='utf-8'))
chips = [c for c in d['comps'] if c['des'].startswith('U')]
N = len(chips)
des = [c['des'] for c in chips]
x = [c['x'] for c in chips]
y0 = [c['y'] for c in chips]
rot = [c['rot'] for c in chips]
layer = [c['layer'] for c in chips]

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp)
    return float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4

L=[];W=[];PADS=[];PH=[]
for c in chips:
    l,w = fpLW(c['fp']); L.append(l); W.append(w)
    pads=[]; ys=[]
    for p in c['pins']:
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        pads.append((p['x']-c['x'], p['y']-c['y'], r))
        ys += [p['y']-c['y']-r, p['y']-c['y']+r]
    PADS.append(pads); PH.append((max(ys)-min(ys))/2 if ys else 0)

poly = next(o['polygon'] for o in d['outline'] if o.get('polygon') and o['polygon'][0]=='R')
YMIN = poly[2]-poly[4]+11.8; YMAX = poly[2]-11.8
LO=[YMIN+PH[i] for i in range(N)]; HI=[YMAX-PH[i] for i in range(N)]

def merge(iv):
    iv=sorted(iv); out=[]
    for a,b in iv:
        if b<=a: continue
        if out and a<=out[-1][1]+1e-9: out[-1]=(out[-1][0],max(out[-1][1],b))
        else: out.append((a,b))
    out=[(a,b) for a,b in out]
    return (out, [a for a,b in out])

def in_iv(v, iv):
    iv,los = iv
    idx = bisect.bisect_right(los, v)-1
    return idx>=0 and iv[idx][1] > v

# 预计算 pair 禁止 Δy 区间（本体重叠 + 焊盘铜箔重叠）
PAIR=[]
for i in range(N):
    for j in range(i+1,N):
        dx=abs(x[i]-x[j])
        iv=[]
        bx=(W[i]+W[j])/2-dx
        if bx>0:
            by=(L[i]+L[j])/2
            if by*bx>4: iv.append((-(by-4.0/bx+1.0), by-4.0/bx+1.0))
        for ax,ay,ar in PADS[i]:
            for bxx,byy,br in PADS[j]:
                dd=(x[i]+ax)-(x[j]+bxx)
                T=ar+br-2.0+0.01
                if T>abs(dd):
                    s=math.sqrt(T*T-dd*dd)
                    off=ay-byy
                    iv.append((-off-s-1.0,-off+s+1.0))
        PAIR.append((i,j,merge(iv)))

# 固定器件禁止 y_i 区间
fixed=[c for c in d['comps'] if not c['des'].startswith('U') and c['des']]
FIXIV=[[] for _ in range(N)]
for c in fixed:
    fl=c.get('layer')
    fps=[]
    for p in c['pins']:
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        fps.append((p['x'],p['y'],r))
    for i in range(N):
        cross = fl!=layer[i]
        iv=[]
        for ax,ay,ar in PADS[i]:
            for bx,by,br in fps:
                dd=(x[i]+ax)-bx
                T=ar+br-2.0+0.01
                if cross: T=min(T,88.0-0.01)
                if T>abs(dd):
                    s=math.sqrt(T*T-dd*dd)
                    off=ay-by
                    iv.append((-off-s-1.0,-off+s+1.0))
        FIXIV[i].extend(iv)
FIXIV=[merge(iv) for iv in FIXIV]

# 排针理想 y
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
j=next(c for c in d['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and (p['net'] or '').upper() not in SKIP: net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
ideal=[]
for c in chips:
    ns=set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ideal.append(sum(net_y[n] for n in ns)/len(ns) if ns else None)

columns=collections.defaultdict(list)
for i in range(N): columns[round(x[i])].append(i)

def conflicts(y):
    c=0
    for i,j,iv in PAIR:
        if in_iv(y[i]-y[j], iv): c+=1
    for i in range(N):
        if in_iv(y[i], FIXIV[i]): c+=1
    return c

def cost(y):
    return conflicts(y)*100000.0 + sum(abs(y[i]-ideal[i])*0.2 for i in range(N) if ideal[i] is not None) + sum(abs(y[i]-y0[i])*0.05 for i in range(N))

y=list(y0)
for col,idxs in columns.items():
    idxs=sorted(idxs,key=lambda k:-y[k])
    top=min(HI[k] for k in idxs)
    for k in idxs: y[k]=min(y[k],top)
    for a,b in zip(idxs,idxs[1:]):
        need=(L[a]+L[b])/2+1.0
        if y[a]-y[b]<need: y[b]=y[a]-need
    bot=min(y[k]-PH[k] for k in idxs)
    if bot<YMIN:
        dy=YMIN-bot
        for k in idxs: y[k]+=dy
        tp=max(y[k]+PH[k] for k in idxs)
        if tp>YMAX:
            dy=YMAX-tp
            for k in idxs: y[k]+=dy

cc=cost(y); best_y=list(y); best_c=cc
print('init conflicts',conflicts(y))
random.seed(20261121)
IT=int(sys.argv[1]) if len(sys.argv)>1 else 120000
T0,TE=300.0,0.02
for it in range(IT):
    T=T0*(TE/T0)**(it/IT)
    k=random.randrange(N); old=y[k]
    step=random.choice([-80,-40,-20,-10,-5,-2,-1,1,2,5,10,20,40,80])
    ny=old+step
    if ny<LO[k] or ny>HI[k]: continue
    y[k]=ny
    nc=cost(y)
    if nc<=cc or random.random()<math.exp((cc-nc)/T):
        cc=nc
        if nc<best_c: best_c=nc; best_y=list(y)
    else: y[k]=old

# 定向修复：把落在禁止区间内的 Δy 推到区间外
y=list(best_y)
for _ in range(4000):
    bad=None
    for i,j,iv in PAIR:
        if in_iv(y[i]-y[j], iv):
            bad=(i,j,iv); break
    if bad is None: break
    i,j,iv=bad; ivs,los=iv; dy=y[i]-y[j]
    k=bisect.bisect_right(los,dy)-1
    a,b=ivs[k]
    cand=[]
    for which,target in ((j, y[i]-(a-1.5)),(j, y[i]-(b+1.5)),
                         (i, y[j]+(a-1.5)),(i, y[j]+(b+1.5))):
        if LO[which]<=target<=HI[which]:
            old=y[which]; y[which]=target
            cc2=conflicts(y)
            if cc2<conflicts(best_y)+1: cand.append((cc2,which,target,old))
            y[which]=old
    if not cand: break
    cand.sort(key=lambda z:z[0])
    _,which,target,_=cand[0]
    y[which]=target
best_y=list(y)
print('final conflicts',conflicts(best_y),'cost',round(cost(best_y),1))
json.dump({des[i]:{'x':x[i],'y':round(best_y[i],3),'rot':rot[i],'layer':layer[i]} for i in range(N)},
          open(OUT,'w',encoding='utf-8'),indent=1)
print('wrote',OUT)
