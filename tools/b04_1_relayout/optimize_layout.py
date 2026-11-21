#!/usr/bin/env python3
"""走线驱动的布局优化（模拟退火）。
约束: 排针/LED 固定; 9 列 x 固定; 芯片本体不重叠; y 间隙>=GAP; 板框内。
目标: 最小化 (a)芯片到其排针网络 y 偏差*连接数 + (b)强连接加权曼哈顿距离
       + (c)连LED的输出级芯片应靠近右侧。
用法: python optimize_layout.py <dump.json> <out.json> [iters] [gap]
"""
import json,sys,collections,random,math,re

dump=json.load(open(sys.argv[1],encoding='utf-8'));outf=sys.argv[2]
ITERS=int(sys.argv[3]) if len(sys.argv)>3 else 200000
GAP=float(sys.argv[4]) if len(sys.argv)>4 else 12.0
comps={c['des']:c for c in dump['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()
def body_L(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp)
    return float(m.group(1))*1000/25.4 if m else 800

# 列 x (固定) 与顺序保持
COLS=[450,845,1220,1600,1980,2366,2756,3141,3535]
X_OF={450:450,845:845,1220:1220,1600:1600,1980:1980,2366:2366,2756:2756,3141:3141,3535:3535}

chips=[c['des'] for c in dump['comps'] if c['des'].startswith('U')]
L={d:body_L(comps[d]['fp']) for d in chips}

# 排针网络 y
j=next(c for c in dump['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}

# 每片芯片: 排针理想 y 与连接数
ideal={};npin={}
for d in chips:
    ns=set(p['net'] for p in comps[d]['pins'] if p['net'] in net_y)
    if ns:
        ideal[d]=sum(net_y[n] for n in ns)/len(ns);npin[d]=len(ns)
    else:
        ideal[d]=None;npin[d]=0

# 芯片间连接权重(所有网络, 排除电源)
uw=collections.Counter()
net2u=collections.defaultdict(set)
for d in chips:
    for p in comps[d]['pins']:
        if p['net'] and norm(p['net']) not in SKIP:net2u[p['net']].add(d)
for n,us in net2u.items():
    us=sorted(us)
    for i in range(len(us)):
        for k in range(i+1,len(us)):uw[(us[i],us[k])]+=1

# LED 连接(经Q/R): LED网络->芯片, 用它们共同的 $内部网络难; 简化: 无直接, 用 deg 代理输出级
# 输出级芯片: 连LED相关的Q/R网络, 这里用右上区域已知: U7123/U7122/U14011 与 LED 同侧(x=3535), 保持靠右
OUT_HINT={'U7123','U7122','U14011'}  # 已知输出级(574), 应靠右

# 初始解: 保持当前列分配, 但允许重排
cur_cols={x:[] for x in COLS}
for d in chips:
    x=round(comps[d]['x'])
    if x not in cur_cols:x=COLS[0]
    cur_cols[x].append(d)

def place_y(col_chips):
    """给定列的芯片顺序, 计算 y 坐标(居中, 间隙尽量 GAP, 不够则压缩)。放不下返回 None。"""
    n=len(col_chips)
    sumL=sum(L[d] for d in col_chips)
    if sumL>3216:return None
    gap=min(GAP,(3216-sumL)/max(n-1,1)) if n>1 else 0
    total=sumL+gap*(n-1)
    y=-(8+(3216-total)/2)  # 第一片顶边(整列在[-8,-3224]内居中)
    res={}
    for d in col_chips:
        cy=y-L[d]/2
        res[d]=cy
        y-=L[d]+gap
    return res

def sol_y(cols):
    ys={}
    for x in COLS:
        r=place_y(cols[x])
        if r is None:return None
        ys.update(r)
    return ys

def cost(ys,cols):
    c=0.0
    # 排针偏差 (只算有排针连接的芯片, 权重=连接数)
    for d in chips:
        if ideal[d] is not None:
            c+=abs(ys[d]-ideal[d])*npin[d]*0.5
    # 芯片间强连接曼哈顿 (x 按列, 权重=网络数, 强连接加重)
    xof={d:next(x for x in COLS if d in cols[x]) for d in chips}
    for (a,b),n in uw.items():
        dist=abs(xof[a]-xof[b])+abs(ys[a]-ys[b])
        w=n*n if n>=4 else n  # 强连接平方加权
        c+=dist*w
    # 输出级靠右
    for d in OUT_HINT:
        x=xof.get(d,0)
        c+=(3937-x)*30
    return c

# 模拟退火: 操作 = 列内重排 / 列间移动
best=None;bestc=1e30
random.seed(42)
cur={x:cur_cols[x][:] for x in COLS}
curys=sol_y(cur);curc=cost(curys,cur)
T0=50000.0;Tend=50.0
for it in range(ITERS):
    T=T0*(Tend/T0)**(it/ITERS)
    op=random.random()
    new={x:cur[x][:] for x in COLS}
    if op<0.5:
        # 列内交换
        x=random.choice(COLS)
        if len(new[x])>=2:
            i,k=random.sample(range(len(new[x])),2)
            new[x][i],new[x][k]=new[x][k],new[x][i]
    else:
        # 列间移动一片
        xs=random.sample(COLS,2)
        if new[xs[0]]:
            d=new[xs[0]].pop(random.randrange(len(new[xs[0]])))
            new[xs[1]].append(d)
    ys=sol_y(new)
    if ys is None:continue
    nc=cost(ys,new)
    if nc<curc or random.random()<math.exp((curc-nc)/T):
        cur,curys,curc=new,ys,nc
    if nc<bestc:
        bestc=nc;best={x:new[x][:] for x in COLS};bestys=ys

print(f'优化完成: best cost={bestc:.0f} (初始 {curc if False else cost(sol_y({x:cur_cols[x][:] for x in COLS}),cur_cols):.0f})')
print('列分配(从上到下):')
for x in COLS:
    col=best[x]
    print(f'  x={x}: '+' '.join(f'{d}@{bestys[d]:.0f}' for d in col))
out={}
for d in chips:
    out[d]={'x':round(comps[d]['x']),'y':round(bestys[d],1),'rot':comps[d]['rot'],'layer':1}
json.dump(out,open(outf,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('写出',outf)
