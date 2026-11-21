#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04-4_CONV1 专用排针对齐/走线优化 (模拟退火)。硬约束: 本体不重叠+焊盘间隙>=6+板框内。
用法: python -I plan_opt.py <board.json> <out_layout.json> [iters] [seed]
"""
import json,sys,re,math,random,copy,collections

board=json.load(open(sys.argv[1],encoding='utf-8'))
outf=sys.argv[2]
ITERS=int(sys.argv[3]) if len(sys.argv)>3 else 300000
SEED=int(sys.argv[4]) if len(sys.argv)>4 else 20261121
AW=float(sys.argv[5]) if len(sys.argv)>5 else 5.0      # weighted align multiplier
AU=float(sys.argv[6]) if len(sys.argv)>6 else 0.0      # unweighted align weight
LW=float(sys.argv[7]) if len(sys.argv)>7 else 0.5      # left bias weight
SW=float(sys.argv[8]) if len(sys.argv)>8 else 2.0      # strong-link weight
random.seed(SEED)

comps={c['des']:c for c in board['comps']}
chips=[c['des'] for c in board['comps'] if c['des'].startswith('U')]
COLS=sorted(set(round(comps[d]['x']) for d in chips))

# board limits from outline polygon (y down negative)
poly=None
for o in board.get('outline',[]):
    if o.get('polygon') and o['polygon'][0]=='R':poly=o['polygon'];break
BX0,BY1=float(poly[1]),float(poly[2])
BX1,BY0=BX0+float(poly[3]),BY1-float(poly[4])
YTOP=BY1-13.0      # top-most allowed pad edge (safety inside 11.8)
YBOT=BY0+13.0      # bottom-most allowed pad edge

def body_L(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return float(m.group(1))*1000/25.4 if m else 800.0

L={};TE={};BE={};HW={}
for d in chips:
    c=comps[d]
    L[d]=body_L(c['fp'])
    te=be=0.0
    hwx=0.0
    for p in c['pins']:
        pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        te=max(te,(p['y']-c['y'])+r)
        be=max(be,(c['y']-p['y'])+r)
        hwx=max(hwx,abs(p['x']-c['x'])+r)
    TE[d]=te;BE[d]=be;HW[d]=hwx

SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()

# J net y
j=next(c for c in board['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
ideal={};npin={}
for d in chips:
    ns=set(p['net'] for p in comps[d]['pins'] if p['net'] in net_y)
    ideal[d]=sum(net_y[n] for n in ns)/len(ns) if ns else None
    npin[d]=len(ns)

# chip-chip strong connections
uw=collections.Counter();net2u=collections.defaultdict(set)
for d in chips:
    for p in comps[d]['pins']:
        if p['net'] and norm(p['net']) not in SKIP:net2u[p['net']].add(d)
for n,us in net2u.items():
    us=sorted(us)
    for a in range(len(us)):
        for b in range(a+1,len(us)):uw[(us[a],us[b])]+=1

GAP=12.0
def sep(a,b):  # center distance between chip a(top) and b(bottom), incl gap
    return max((L[a]+L[b])/2.0, BE[a]+TE[b]) + GAP

def place(cols,anchor):
    ys={};gaps={}
    for x in COLS:
        cl=cols[x];n=len(cl)
        if n==0:gaps[x]=GAP;continue
        seps=[sep(cl[i],cl[i+1]) for i in range(n-1)]
        totalH=sum(seps)
        a_max=YTOP-TE[cl[0]]
        a_min=YBOT+BE[cl[-1]]+totalH
        gaps[x]=GAP
        if a_min>a_max+0.01:
            # shrink gap to fit (min 6)
            need=GAP-(a_min-a_max)/max(n-1,1)
            if need<6.0:return None,None
            seps=[max((L[cl[i]]+L[cl[i+1]])/2.0,BE[cl[i]]+TE[cl[i+1]])+need for i in range(n-1)]
            totalH=sum(seps)
            a_min=YBOT+BE[cl[-1]]+totalH;gaps[x]=need
        ay=min(max(anchor[x],a_min),a_max)
        ys[cl[0]]=ay
        for i in range(1,n):ys[cl[i]]=ys[cl[i-1]]-seps[i-1]
    return ys,gaps

def cross_conflict(ys,cols):
    for xi in range(len(COLS)-1):
        x1,x2=COLS[xi],COLS[xi+1]
        needx_spacing=x2-x1
        for d1 in cols[x1]:
            for d2 in cols[x2]:
                if needx_spacing < HW[d1]+HW[d2]+6:
                    needy=max(TE[d1]+BE[d2],TE[d2]+BE[d1],(L[d1]+L[d2])/2)+6
                    if abs(ys[d1]-ys[d2])<needy:return True
    return False

def cost(ys,gaps,cols):
    xof={d:x for x in COLS for d in cols[x]}
    c=0.0
    # 1) pin y align (weighted by npin + unweighted component)
    for d in chips:
        if ideal[d] is not None:
            c+=abs(ys[d]-ideal[d])*(npin[d]*AW+AU)
    # 2) more J-connections -> left
    for d in chips:
        c+=npin[d]*xof[d]*LW
    # 3) strong links adjacent (low weight)
    for (a,b),n in uw.items():
        if n>=4:
            c+=(abs(xof[a]-xof[b])+abs(ys[a]-ys[b]))*n*SW
    # 4) gap reward
    for x in COLS:
        if cols[x]:c+=max(0.0,12-gaps[x])*100*len(cols[x])
    return c

# init: keep original column assignment, seed anchor=orig top y, order by ideal y desc
INIT={x:[] for x in COLS}
ANCH={x:0.0 for x in COLS}
for d in chips:
    x=round(comps[d]['x']);INIT[x].append(d);
for x in COLS:
    if INIT[x]:ANCH[x]=max(comps[d]['y'] for d in INIT[x])
    # sort by ideal y descending (top = closest to 0)
    INIT[x].sort(key=lambda d:(-(ideal[d] if ideal[d] is not None else -1700)))

cys,cg=place(INIT,ANCH)
if cys is None or cross_conflict(cys,INIT):
    print('INIT invalid');sys.exit(1)
cc=cost(cys,cg,INIT)
bestc=cc;best=copy.deepcopy(INIT);bestanch=dict(ANCH);bestys=dict(cys);bestg=dict(cg)

cur=copy.deepcopy(INIT);anch=dict(ANCH)
T0=40000.0;Tend=5.0;accept=0
for it in range(ITERS):
    T=T0*(Tend/T0)**(it/ITERS)
    new=copy.deepcopy(cur);na=dict(anch)
    op=random.random()
    if op<0.30:
        x=random.choice(COLS)
        if len(new[x])>=2:
            a,b=random.sample(range(len(new[x])),2);new[x][a],new[x][b]=new[x][b],new[x][a]
    elif op<0.55:
        xs=random.sample(COLS,2)
        if new[xs[0]]:
            d=new[xs[0]].pop(random.randrange(len(new[xs[0]])));new[xs[1]].append(d)
            new[xs[1]].sort(key=lambda dd:(-(ideal[dd] if ideal[dd] is not None else -1700)))
    elif op<0.70:
        xi=random.randrange(len(COLS)-1);x1,x2=COLS[xi],COLS[xi+1]
        if new[x1] and new[x2]:
            a=random.randrange(len(new[x1]));b=random.randrange(len(new[x2]))
            new[x1][a],new[x2][b]=new[x2][b],new[x1][a]
    else:
        x=random.choice(COLS)
        na[x]+=random.gauss(0,250)
    ys,g=place(new,na)
    if ys is None:continue
    if cross_conflict(ys,new):continue
    nc=cost(ys,g,new)
    if nc<cc or random.random()<math.exp((cc-nc)/T):
        cur,anch,cc=new,na,nc;accept+=1
        if nc<bestc:
            bestc=nc;best=copy.deepcopy(new);bestanch=dict(na);bestys=dict(ys);bestg=dict(g)

# rebuild final placement deterministically
fys,fg=place(best,bestanch)
print(f'完成 cost={bestc:.0f} (初始 {cc:.0f}), 接受{accept}次')
for x in COLS:
    print(f'  x={x} gap={fg[x]:.1f}: '+' '.join(f'{d}@{fys[d]:.0f}(n{npin[d]})' for d in best[x]))

out={}
for d in chips:
    x=next(x for x in COLS if d in best[x])
    out[d]={'x':x,'y':round(fys[d],1),'rot':comps[d]['rot'],'layer':comps[d]['layer']}
json.dump(out,open(outf,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('写出',outf)
