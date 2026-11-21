#!/usr/bin/env python3
"""B05-2_POOL1 离线布局优化（模拟退火）。纯离线，不碰 EDA。
保持 6 列 X 不变；拆散满员 4 片列；列内间隙目标 10mil(>=8)；
目标: 排针对齐 + 连接多靠左 + 强连接相邻。
"""
import json, re, collections, random, math, copy, sys

BOARD='tools/B05_batch/data/B05-2_POOL1_board.json'
OUTF='tools/B05_batch/plans/B05-2_POOL1/layout.json'
d=json.load(open(BOARD,encoding='utf-8'))
comps={c['des']:c for c in d['comps']}
COLS=[390,954,1524,2100,2676,3246]
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (800,250)

chips=[c['des'] for c in d['comps'] if c['des'].startswith('U')]
L={};HW={};VH={};HALF={}
for des in chips:
    c=comps[des]; Ll,Ww=fpLW(c['fp']); L[des]=Ll; HALF[des]=Ll/2
    xs=[];ys=[]
    for p in c['pins']:
        pa=p.get('pad') or []; r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        xs+=[p['x']-r-c['x'],p['x']+r-c['x']]
        ys+=[p['y']-r-c['y'],p['y']+r-c['y']]
    HW[des]=max(max(xs),-min(xs)); VH[des]=max(max(ys),-min(ys))

# 排针网络 y
j=next(c for c in d['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
ideal={};npin={}
for des in chips:
    ns=set(p['net'] for p in comps[des]['pins'] if p['net'] in net_y)
    ideal[des]=sum(net_y[n] for n in ns)/len(ns) if ns else None
    npin[des]=len(ns)

# U-U 强连接
uw=collections.Counter();net2u=collections.defaultdict(set)
for des in chips:
    for p in comps[des]['pins']:
        if p['net'] and norm(p['net']) not in SKIP:net2u[p['net']].add(des)
for n,us in net2u.items():
    us=sorted(us)
    for a in range(len(us)):
        for b in range(a+1,len(us)):uw[(us[a],us[b])]+=1

YMIN=-3228.3465+11.8   # -3216.5465
YMAX=-11.8

def place(cols):
    ys={};gaps={}
    for ci in range(len(COLS)):
        cl=cols[ci];n=len(cl)
        if n==0:gaps[ci]=None;continue
        g=10.0
        while True:
            off=[0.0]
            for i in range(1,n):
                off.append(off[-1]+HALF[cl[i-1]]+HALF[cl[i]]+g)
            top_lim=YMAX-VH[cl[0]]
            bot_lim=YMIN+VH[cl[-1]]
            lo=bot_lim+off[-1];hi=top_lim
            if lo<=hi+1e-6:break
            g-=0.25
            if g<6.0:return None,None
        gaps[ci]=g
        wt={dd:(npin[dd]+1) for dd in cl}
        def f(y0):return sum(wt[dd]*abs(y0-off[i]-ideal[dd]) for i,dd in enumerate(cl) if ideal[dd] is not None)
        cands=[lo,hi]
        for i,dd in enumerate(cl):
            if ideal[dd] is not None:
                v=ideal[dd]+off[i]
                if lo-1e-6<=v<=hi+1e-6:cands.append(v)
        y0=min(cands,key=f)
        for i,dd in enumerate(cl):ys[dd]=y0-off[i]
    return ys,gaps

def cost(ys,gaps,cols):
    xof={}
    for ci in range(len(COLS)):
        for dd in cols[ci]:xof[dd]=COLS[ci]
    c=0.0
    for dd in chips:
        if ideal[dd] is not None:
            c+=abs(ys[dd]-ideal[dd])*(npin[dd]+1)*2.0
    ci_of={dd:ci for ci in range(len(COLS)) for dd in cols[ci]}
    for dd in chips:
        c+=npin[dd]*ci_of[dd]*260.0
    for (a,b),s in uw.items():
        if s>=4:
            c+=s*(abs(xof[a]-xof[b])/570.0+abs(ys[a]-ys[b])/900.0)*420.0
    for ci in range(len(COLS)):
        if cols[ci]:c+=max(0,8-gaps[ci])*80
    return c

# 初始: 原列分配, 原 y 降序
init=[[] for _ in COLS]
for des,y in sorted(((des,comps[des]['y']) for des in chips),key=lambda t:-t[1]):
    x=comps[des]['x'];ci=min(range(len(COLS)),key=lambda i:abs(COLS[i]-x))
    init[ci].append(des)
cur=copy.deepcopy(init)
cys,cg=place(cur)
if cys is None:
    print('INIT infeasible');sys.exit(1)
cc=cost(cys,cg,cur)
bestc=cc;best=copy.deepcopy(cur);bestys=cys;bestg=cg
print('INIT cost',round(cc),'cols',[[d for d in c] for c in init])

random.seed(20261121)
ITERS=400000
T0=60000.0;Tend=5.0
acc=0
for it in range(ITERS):
    T=T0*(Tend/T0)**(it/ITERS)
    new=copy.deepcopy(cur)
    op=random.random()
    if op<0.35:
        # 列内换序
        ci=random.randrange(len(COLS))
        if len(new[ci])>=2:
            a,b=random.sample(range(len(new[ci])),2);new[ci][a],new[ci][b]=new[ci][b],new[ci][a]
    elif op<0.72:
        # 移动一片到另一列(随机插入)
        ci,cj=random.sample(range(len(COLS)),2)
        if new[ci] and len(new[cj])<3:
            idx=random.randrange(len(new[ci]));dd=new[ci].pop(idx)
            pos=random.randrange(len(new[cj])+1);new[cj].insert(pos,dd)
    else:
        # 两列交换一片
        ci,cj=random.sample(range(len(COLS)),2)
        if new[ci] and new[cj]:
            a=random.randrange(len(new[ci]));b=random.randrange(len(new[cj]))
            new[ci][a],new[cj][b]=new[cj][b],new[ci][a]
    if any(len(c)>3 for c in new):continue
    ys,g=place(new)
    if ys is None:continue
    nc=cost(ys,g,new)
    if nc<cc or random.random()<math.exp((cc-nc)/T):
        cur,cc=new,nc;acc+=1
        if nc<bestc:bestc=nc;best=copy.deepcopy(new);bestys=ys;bestg=g

print('BEST cost',round(bestc),'accept',acc)
out={}
for ci in range(len(COLS)):
    print(f'COL x={COLS[ci]} gap={bestg[ci]} n={len(best[ci])}')
    for dd in best[ci]:
        print(f'   {dd} y={bestys[dd]:.1f} ideal={ideal[dd]} npin={npin[dd]} L={L[dd]:.0f} VH={VH[dd]:.0f}')
        out[dd]={'x':COLS[ci],'y':round(bestys[dd],1),'rot':comps[dd]['rot'],'layer':comps[dd]['layer']}
dev=sum(abs(bestys[dd]-ideal[dd]) for dd in chips if ideal[dd] is not None)
print('pin_deviation(est,unweighted)=',round(dev))
json.dump(out,open(OUTF,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUTF)
