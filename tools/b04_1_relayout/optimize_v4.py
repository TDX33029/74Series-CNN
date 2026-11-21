#!/usr/bin/env python3
"""排针对齐优先的布局优化 v4。
硬约束: 本体不重叠(列内gap), 相邻列焊盘不冲突(y错开>=6), 板框内, LED/排针固定。
目标(按优先级): 1)排针y对齐(权重高) 2)排针连接多的靠左 3)强连接相邻(低权重)。
用法: python optimize_v4.py <dump.json> <out.json> [iters]
"""
import json,sys,collections,random,math,re,copy

dump=json.load(open(sys.argv[1],encoding='utf-8'));outf=sys.argv[2]
ITERS=int(sys.argv[3]) if len(sys.argv)>3 else 400000
comps={c['des']:c for c in dump['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()
def body_L(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp)
    return float(m.group(1))*1000/25.4 if m else 800
def pad_hw(c):
    xs=[]
    for p in c['pins']:
        pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        xs+=[p['x']-r-c['x'],p['x']+r-c['x']]
    return max(max(xs),-min(xs))
def pad_vh(c):
    ys=[]
    for p in c['pins']:
        pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        ys+=[p['y']-r-c['y'],p['y']+r-c['y']]
    return max(max(ys),-min(ys))

COLS=[450,845,1220,1600,1980,2366,2756,3141,3535]
chips=[c['des'] for c in dump['comps'] if c['des'].startswith('U')]
L={d:body_L(comps[d]['fp']) for d in chips}
HW={d:pad_hw(comps[d]) for d in chips}
VH={d:pad_vh(comps[d]) for d in chips}

# 排针网络 y
j=next(c for c in dump['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
# 每片: 理想y, 排针连接数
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

# 输出级(连LED的574)应靠右; LED列 x=3847
OUT={'U7122','U7123','U14011'}

# 每列原始顶部 y(锚点)
COL_TOP={}
for x in COLS:
    cl=[d for d in chips if round(comps[d]['x'])==x]
    if cl:COL_TOP[x]=max(comps[d]['y'] for d in cl)

def place(cols):
    ys={};gaps={}
    for x in COLS:
        cl=cols[x];n=len(cl)
        if n==0:gaps[x]=12;continue
        sumL=sum(L[d] for d in cl)
        if sumL+0.5*(n-1)>3216:return None,None
        gap=min(12.0,(3216-sumL)/max(n-1,1)) if n>1 else 12.0
        gaps[x]=gap
        # 顶部锚点: 第一片中心y = 该列原顶片中心y
        cy=COL_TOP.get(x,-200)
        cy=min(cy,-8-L[cl[0]]/2)
        # 若底部越界, 整体上移
        span=sum(L[d] for d in cl)+gap*(n-1)
        bottom=cy-span+L[cl[0]]/2  # 近似
        if bottom<-3218:
            cy+=(-3218-bottom)
            cy=min(cy,-8-L[cl[0]]/2)
        for i,d in enumerate(cl):
            if i>0:cy-=(L[cl[i-1]]+L[d])/2+gap
            ys[d]=cy
        # 底部越界检查(焊盘)
        mb=min(ys[d]-VH[d] for d in cl)
        if mb<-3222:
            print('DEBUG bottom overflow x=',x,'mb=',round(mb,1),'cl=',[d for d in cl],'ys=',{d:round(ys[d]) for d in cl});return None,None
    return ys,gaps

def conflict(ys,cols):
    """相邻列焊盘 y 冲突检测"""
    for xi in range(len(COLS)-1):
        x1,x2=COLS[xi],COLS[xi+1]
        for d1 in cols[x1]:
            for d2 in cols[x2]:
                # 焊盘 x 间距 = 列间距; 需 >= 半宽和+6
                needx=HW[d1]+HW[d2]+6
                if (x2-x1)<needx:
                    # x 不够, 必须 y 错开
                    needy=VH[d1]+VH[d2]+6
                    if abs(ys[d1]-ys[d2])<needy:
                        return True
    return False

def cost(ys,gaps,cols):
    xof={d:x for x in COLS for d in cols[x]}
    c=0.0
    # 1) 排针 y 对齐(首要, 高权重): 偏差*连接数
    for d in chips:
        if ideal[d] is not None:
            c+=abs(ys[d]-ideal[d])*npin[d]*3
    # 2) 排针连接多的靠左: 连接数*x (x越小越好)
    for d in chips:
        c+=npin[d]*xof[d]*0.5
    # 3) 强连接相邻(低权重, 线性)
    for (a,b),n in uw.items():
        if n>=4:
            c+=(abs(xof[a]-xof[b])+abs(ys[a]-ys[b]))*n*3
    # 4) 输出级靠右
    for d in OUT:
        c+=(3535-xof[d])*200
    # 5) 间隙奖励
    for x in COLS:
        if cols[x]:c+=max(0,12-gaps[x])*100*len(cols[x])
    return c

# 初始: 当前列分配(从当前坐标)
INIT={x:[] for x in COLS}
for d in chips:INIT[round(comps[d]['x'])].append(d)

random.seed(2026)
cur=copy.deepcopy(INIT)
cys,cg=place(cur)
if cys is None:
    print('INIT place invalid');sys.exit(1)
if conflict(cys,cur):
    print('INIT conflict invalid')
    for xi in range(len(COLS)-1):
        x1,x2=COLS[xi],COLS[xi+1]
        for d1 in cur[x1]:
            for d2 in cur[x2]:
                needx=HW[d1]+HW[d2]+6
                if (x2-x1)<needx and abs(cys[d1]-cys[d2])<VH[d1]+VH[d2]+6:
                    print(f'  CONFLICT {d1}(x{x1},y{cys[d1]:.0f}) <-> {d2}(x{x2},y{cys[d2]:.0f}) needx{needx:.0f} needy{VH[d1]+VH[d2]+6:.0f}')
    sys.exit(1)
cc=cost(cys,cg,cur)
bestc=cc;best=copy.deepcopy(cur);bestys=cys;bestg=cg
T0=50000.0;Tend=10.0
accept=0
for it in range(ITERS):
    T=T0*(Tend/T0)**(it/ITERS)
    new=copy.deepcopy(cur)
    op=random.random()
    if op<0.4:
        x=random.choice(COLS)
        if len(new[x])>=2:
            a,b=random.sample(range(len(new[x])),2);new[x][a],new[x][b]=new[x][b],new[x][a]
    elif op<0.75:
        xs=random.sample(COLS,2)
        if new[xs[0]]:
            d=new[xs[0]].pop(random.randrange(len(new[xs[0]])));new[xs[1]].append(d)
    else:
        # 相邻列交换一片
        xi=random.randrange(len(COLS)-1);x1,x2=COLS[xi],COLS[xi+1]
        if new[x1] and new[x2]:
            a=random.randrange(len(new[x1]));b=random.randrange(len(new[x2]))
            new[x1][a],new[x2][b]=new[x2][b],new[x1][a]
    ys,g=place(new)
    if ys is None:continue
    if conflict(ys,new):continue   # 硬约束
    nc=cost(ys,g,new)
    if nc<cc or random.random()<math.exp((cc-nc)/T):
        cur,cc=new,nc;accept+=1
        if nc<bestc:bestc=nc;best=copy.deepcopy(new);bestys=ys;bestg=g

print(f'完成 cost={bestc:.0f} (初始 {cc:.0f}), 接受{accept}次')
print('列分配(上->下) + 间隙:')
for x in COLS:
    print(f'  x={x} gap={bestg[x]:.1f}: '+' '.join(f'{d}@{bestys[d]:.0f}' for d in best[x]))
def xof0(d,cols):
    for x in COLS:
        if d in cols[x]:return x
    return COLS[0]
out={}
for d in chips:out[d]={'x':xof0(d,best),'y':round(bestys[d],1),'rot':comps[d]['rot'],'layer':1}
json.dump(out,open(outf,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('写出',outf)
