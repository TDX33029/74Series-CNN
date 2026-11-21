#!/usr/bin/env python3
"""联合优化: 走线跨度 + y间隙奖励。允许列间移动(LED固定, 9列x固定)。
目标 = 走线成本 - 间隙奖励(每列平均间隙<target 时惩罚)。
"""
import json,sys,collections,random,math,re,copy

dump=json.load(open(sys.argv[1],encoding='utf-8'));outf=sys.argv[2]
ITERS=int(sys.argv[3]) if len(sys.argv)>3 else 500000
TARGET=float(sys.argv[4]) if len(sys.argv)>4 else 12.0
comps={c['des']:c for c in dump['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()
def body_L(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp)
    return float(m.group(1))*1000/25.4 if m else 800

COLS=[450,845,1220,1600,1980,2366,2756,3141,3535]
chips=[c['des'] for c in dump['comps'] if c['des'].startswith('U')]
L={d:body_L(comps[d]['fp']) for d in chips}

# 排针网络 y
j=next(c for c in dump['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
ideal={};npin={}
for d in chips:
    ns=set(p['net'] for p in comps[d]['pins'] if p['net'] in net_y)
    ideal[d]=sum(net_y[n] for n in ns)/len(ns) if ns else None
    npin[d]=len(ns)

# 芯片间连接权重
uw=collections.Counter();net2u=collections.defaultdict(set)
for d in chips:
    for p in comps[d]['pins']:
        if p['net'] and norm(p['net']) not in SKIP:net2u[p['net']].add(d)
for n,us in net2u.items():
    us=sorted(us)
    for a in range(len(us)):
        for b in range(a+1,len(us)):uw[(us[a],us[b])]+=1

# 每片的引脚相对偏移(用于真实网络跨度)
pads_rel={}
for d in chips:
    c=comps[d]
    pads_rel[d]=[(p['x']-c['x'],p['y']-c['y'],p['net']) for p in c['pins']]
# 所有网络的成员(芯片中心x,y 由解给出)
net_members=collections.defaultdict(list)  # net -> list of (des, relx, rely)
for d in chips:
    for rx,ry,n in pads_rel[d]:
        if n and norm(n) not in SKIP:net_members[n].append((d,rx,ry))
# LED/Q/R 的固定点(不参与重排)
fixed_pts=collections.defaultdict(list)
for c in dump['comps']:
    if not c['des'].startswith('U'):
        for p in c['pins']:
            if p['net'] and norm(p['net']) not in SKIP:
                fixed_pts[p['net']].append((p['x'],p['y']))

# 输出级(连LED的574)靠右
OUT_HINT={'U7123','U7122','U14011'}

def place(cols):
    ys={};gaps={}
    for x in COLS:
        cl=cols[x];n=len(cl)
        if n==0:gaps[x]=TARGET;continue
        sumL=sum(L[d] for d in cl)
        if sumL>3216:return None,None  # 放不下
        gap=min(TARGET,(3210-sumL)/max(n-1,1)) if n>1 else TARGET
        gaps[x]=gap
        y=-(8+(3216-(sumL+gap*(n-1)))/2)
        for d in cl:
            ys[d]=y-L[d]/2
            y-=L[d]+gap
    return ys,gaps

def cost(ys,gaps,cols):
    xof={d:x for x in COLS for d in cols[x]}
    c=0.0
    # 真实网络跨度
    for n,mem in net_members.items():
        pts=[(xof[d]+rx,ys[d]+ry) for d,rx,ry in mem]
        pts+=fixed_pts.get(n,[])
        if len(pts)<2:continue
        xs=[p[0] for p in pts];yy=[p[1] for p in pts]
        c+=(max(xs)-min(xs))+(max(yy)-min(yy))
    # 输出级靠右
    for d in OUT_HINT:
        if d in xof:c+=(3937-xof[d])*40

    # 跨列焊盘冲突惩罚(相邻列 y 接近时)
    PWIDTH={d:380 for d in chips}  # 近似焊盘x跨度(保守取最大)
    for xi in range(len(COLS)-1):
        x1,x2=COLS[xi],COLS[xi+1]
        colgap=x2-x1
        for d1 in cols.get(x1,[]):
            for d2 in cols.get(x2,[]):
                dy=abs(ys[d1]-ys[d2])
                # 两片本体半长和(近似焊盘纵向)
                need=(L[d1]+L[d2])/2
                if dy<need and colgap < 400:
                    c+=(need-dy)*200
    # 间隙奖励(目标TARGET): 缺口越大惩罚越大
    for x in COLS:
        if cols[x]:
            c+=max(0,TARGET-gaps[x])*300*len(cols[x])
    return c

# 初始: 当前列分配
init_map=json.load(open('tools/b04_1_relayout/init_cols.json',encoding='utf-8'))
INIT={x:[] for x in COLS}
for d in chips:
    x=init_map.get(d,COLS[0])
    if x not in INIT:x=COLS[0]
    INIT[x].append(d)

random.seed(123)
cur={x:INIT[x][:] for x in COLS}
for x in COLS:random.shuffle(cur[x])
cys,cg=place(cur)
if cys is None:
    print('INIT invalid');sys.exit(1)
cc=cost(cys,cg,cur)
bestc=cc;best=copy.deepcopy(cur);bestys=cys;bestg=cg
T0=80000.0;Tend=20.0
for it in range(ITERS):
    T=T0*(Tend/T0)**(it/ITERS)
    new=copy.deepcopy(cur)
    op=random.random()
    if op<0.45:
        x=random.choice(COLS)
        if len(new[x])>=2:
            a,b=random.sample(range(len(new[x])),2);new[x][a],new[x][b]=new[x][b],new[x][a]
    elif op<0.85:
        xs=random.sample(COLS,2)
        if new[xs[0]]:
            d=new[xs[0]].pop(random.randrange(len(new[xs[0]])));new[xs[1]].append(d)
    else:
        x=random.choice(COLS)
        if len(new[x])>=2:
            a,b=random.sample(range(len(new[x])),2);new[x][a],new[x][b]=new[x][b],new[x][a]
    ys,g=place(new)
    if ys is None:continue
    nc=cost(ys,g,new)
    if nc<cc or random.random()<math.exp((cc-nc)/T):
        cur,cc=new,nc
        if nc<bestc:bestc=nc;best=copy.deepcopy(new);bestys=ys;bestg=g

print(f'完成 cost={bestc:.0f} (初始 {cc:.0f})')
print('列分配(上->下) + 间隙:')
for x in COLS:
    print(f'  x={x} gap={bestg[x]:.1f}: '+' '.join(f'{d}@{bestys[d]:.0f}' for d in best[x]))
out={}
xof={d:x for x in COLS for d in best[x]}
for d in chips:out[d]={'x':xof[d],'y':round(bestys[d],1),'rot':comps[d]['rot'],'layer':1}
json.dump(out,open(outf,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('写出',outf)
