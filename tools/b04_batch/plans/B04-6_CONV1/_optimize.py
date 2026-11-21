#!/usr/bin/env python3
"""B04-6_CONV1 专用模拟退火布局优化器（离线，不碰 EDA）。
几何全部逐片从 board.json 实测解析。硬约束: 本体不重叠 + 相邻列焊盘x错开 + 板框内。
目标: 排针对齐(高权重) + 连接多的靠左 + 强连接相邻(低权重) + 间隙奖励。
用法: python -I _optimize.py <board.json> <out_layout.json> [iters] [seed] [wpin] [wgap]
"""
import json, sys, collections, random, math, re, copy

board = json.load(open(sys.argv[1], encoding='utf-8'))
outf = sys.argv[2]
ITERS = int(sys.argv[3]) if len(sys.argv) > 3 else 500000
SEED  = int(sys.argv[4]) if len(sys.argv) > 4 else 20261121
WPIN  = float(sys.argv[5]) if len(sys.argv) > 5 else 5.0
WGAP  = float(sys.argv[6]) if len(sys.argv) > 6 else 5.0
WLEFT = float(sys.argv[7]) if len(sys.argv) > 7 else 0.5

COLS = [425, 815, 1200, 1585, 1970, 2363, 2771]
SKIP = {'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n): return (n or '').upper()

comps = {c['des']: c for c in board['comps']}
chips = [c['des'] for c in board['comps'] if c['des'].startswith('U')]

# ---- 逐片实测几何 ----
def body_L(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp)
    return float(m.group(1))*1000/25.4 if m else 800.0
def pad_hw(c):
    xs=[]
    for p in c['pins']:
        pa=p.get('pad') or []; r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        xs += [p['x']-r-c['x'], p['x']+r-c['x']]
    return max(max(xs), -min(xs))
def pad_vh(c):
    ys=[]
    for p in c['pins']:
        pa=p.get('pad') or []; r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        ys += [p['y']-r-c['y'], p['y']+r-c['y']]
    return max(max(ys), -min(ys))

L  = {d: body_L(comps[d]['fp']) for d in chips}
HW = {d: pad_hw(comps[d]) for d in chips}
VH = {d: pad_vh(comps[d]) for d in chips}

# ---- 排针理想 y / 连接数 ----
j = next(c for c in board['comps'] if c['des'].startswith('J'))
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:
        net_y[p['net']].append(p['y'])
net_y = {n: sum(v)/len(v) for n,v in net_y.items()}
ideal, npin = {}, {}
for d in chips:
    ns = set(p['net'] for p in comps[d]['pins'] if p['net'] in net_y)
    ideal[d] = sum(net_y[n] for n in ns)/len(ns) if ns else None
    npin[d]  = len(ns)

# ---- 芯片间连接权重 ----
uw = collections.Counter(); net2u = collections.defaultdict(set)
for d in chips:
    for p in comps[d]['pins']:
        if p['net'] and norm(p['net']) not in SKIP:
            net2u[p['net']].add(d)
for n,us in net2u.items():
    us = sorted(us)
    for a in range(len(us)):
        for b in range(a+1,len(us)):
            uw[(us[a],us[b])] += 1
strong = [(a,b,n) for (a,b),n in uw.items() if n>=3]

# ---- 板框 y 约束（实测 outline）----
poly = next(o['polygon'] for o in board['outline'] if o.get('polygon') and o['polygon'][0]=='R')
BY1, BY0 = float(poly[2]), float(poly[2])-float(poly[4])   # BY1=-0, BY0=-3228.35
TOP_LIM = BY1 - 13.0       # 中心上限(留 13mil: 11.8 + 余量)
BOT_LIM = BY0 + 15.0       # 中心下限(留 15mil)

# 各列原始顶部 y(锚点)
COL_TOP = {}
for x in COLS:
    cl = [d for d in chips if round(comps[d]['x'])==x]
    if cl: COL_TOP[x] = max(comps[d]['y'] for d in cl)

def place(cols):
    """给定列分配(每列列表, 顶->底任意顺序由调用方定), 计算 y 与 gap。"""
    ys={}; gaps={}
    for x in COLS:
        cl = cols[x]; n=len(cl)
        if n==0:
            gaps[x]=12.0; continue
        top_d, bot_d = cl[0], cl[-1]
        cy_anchor = min(COL_TOP.get(x, TOP_LIM-VH[top_d]-50), TOP_LIM-VH[top_d])
        if n==1:
            gaps[x]=12.0
            ys[cl[0]] = max(cy_anchor, BOT_LIM+VH[bot_d])
            continue
        # 列内相邻中心距下界: 焊盘外沿间隙>=7mil(simulate硬限6, 留1mil余量)
        PADMARGIN=7.0
        minseps = [VH[cl[i]]+VH[cl[i+1]]+PADMARGIN for i in range(n-1)]
        bodyseps= [(L[cl[i]]+L[cl[i+1]])/2 for i in range(n-1)]
        des_seps= [max(ms, bs+12.0) for ms,bs in zip(minseps,bodyseps)]
        avail = cy_anchor - (BOT_LIM + VH[bot_d])
        if sum(minseps) > avail:
            return None, None
        if sum(des_seps) <= avail:
            seps = des_seps
            gap = 12.0
        else:
            extra_total = avail - sum(minseps)
            room = min(ds-ms for ds,ms in zip(des_seps,minseps))
            ex = min(extra_total/(n-1), room)
            seps = [ms+ex for ms in minseps]
            gap = sum(s-b for s,b in zip(seps,bodyseps))/(n-1)
        gaps[x]=gap
        cy = cy_anchor
        ys[cl[0]]=cy
        for i in range(1,n):
            cy -= seps[i-1]
            ys[cl[i]]=cy
        # 越界校验(焊盘矩形)
        if max(ys[d]+VH[d] for d in cl) > BY1-11.5: return None,None
        if min(ys[d]-VH[d] for d in cl) < BY0+11.5: return None,None
    return ys, gaps

def conflict(ys, cols):
    """相邻列焊盘 x 冲突检测: x 不够则须 y 错开。"""
    for xi in range(len(COLS)-1):
        x1,x2 = COLS[xi], COLS[xi+1]
        for d1 in cols[x1]:
            for d2 in cols[x2]:
                needx = HW[d1]+HW[d2]+6
                if (x2-x1) < needx:
                    needy = VH[d1]+VH[d2]+6
                    if abs(ys[d1]-ys[d2]) < needy:
                        return True
    return False

def cost(ys,gaps,cols):
    xof={d:x for x in COLS for d in cols[x]}
    c=0.0
    # 1) 排针对齐: 偏差 * 连接数 * 权重
    for d in chips:
        if ideal[d] is not None:
            c += abs(ys[d]-ideal[d]) * npin[d] * WPIN
    # 2) 连接多的靠左
    for d in chips:
        c += npin[d] * xof[d] * WLEFT
    # 3) 强连接相邻(低权重, 线性)
    for a,b,n in strong:
        c += (abs(xof[a]-xof[b]) + abs(ys[a]-ys[b])) * n * 2.0
    # 4) 间隙奖励: gap 越接近 12 越好
    for x in COLS:
        if cols[x]:
            c += max(0.0, 12.0-gaps[x]) * WGAP * len(cols[x]) * 10
    return c

# 初始: 当前列分配, 按理想 y 降序(top->bottom 对应 y 从大到小)
INIT={x:[] for x in COLS}
for d in chips: INIT[round(comps[d]['x'])].append(d)
def sort_col(cl):
    return sorted(cl, key=lambda d: (-(ideal[d] if ideal[d] is not None else -1e9)))
for x in COLS: INIT[x]=sort_col(INIT[x])

random.seed(SEED)
cur=copy.deepcopy(INIT)
cys,cg=place(cur)
if cys is None or conflict(cys,cur):
    print('INIT invalid'); sys.exit(1)
cc=cost(cys,cg,cur)
bestc=cc; best=copy.deepcopy(cur); bestys=cys; bestg=cg

T0=80000.0; Tend=8.0
accept=0
for it in range(ITERS):
    T=T0*(Tend/T0)**(it/ITERS)
    new=copy.deepcopy(cur)
    op=random.random()
    if op<0.35:
        # 列内交换两片
        x=random.choice(COLS)
        if len(new[x])>=2:
            a,b=random.sample(range(len(new[x])),2)
            new[x][a],new[x][b]=new[x][b],new[x][a]
    elif op<0.55:
        # 列内按理想y重排(局部扰动)
        x=random.choice(COLS)
        if len(new[x])>=2:
            a,b=sorted(random.sample(range(len(new[x])),2))
            seg=new[x][a:b+1]
            random.shuffle(seg)
            new[x][a:b+1]=seg
    elif op<0.80:
        # 跨列移动一片
        xs=random.sample(COLS,2)
        if new[xs[0]]:
            d=new[xs[0]].pop(random.randrange(len(new[xs[0]])))
            new[xs[1]].append(d)
    else:
        # 相邻列交换一片
        xi=random.randrange(len(COLS)-1); x1,x2=COLS[xi],COLS[xi+1]
        if new[x1] and new[x2]:
            a=random.randrange(len(new[x1])); b=random.randrange(len(new[x2]))
            new[x1][a],new[x2][b]=new[x2][b],new[x1][a]
    # 每列规范排序: top->bottom 按 ideal y 降序
    for x in COLS: new[x]=sort_col(new[x])
    ys,g=place(new)
    if ys is None: continue
    if conflict(ys,new): continue
    nc=cost(ys,g,new)
    if nc<cc or random.random()<math.exp((cc-nc)/T):
        cur,cc=new,nc; accept+=1
        if nc<bestc:
            bestc=nc; best=copy.deepcopy(new); bestys=ys; bestg=g

print(f'完成 cost={bestc:.0f} (初始 {cost(cys,cg,INIT):.0f}), 接受{accept}次')
print('列分配(上->下) + 间隙 + 理想y:')
for x in COLS:
    parts=[]
    for d in best[x]:
        iy=round(ideal[d]) if ideal[d] is not None else None
        parts.append(f'{d}@{bestys[d]:.0f}(ideal{iy},n{npin[d]})')
    print(f'  x={x} gap={bestg[x]:.1f}: '+' '.join(parts))
# 写出 layout.json (保持 rot/layer 原值)
out={}
for d in chips:
    for x in COLS:
        if d in best[x]:
            out[d]={'x':x,'y':round(bestys[d],1),'rot':comps[d]['rot'],'layer':comps[d]['layer']}
            break
json.dump(out, open(outf,'w',encoding='utf-8'), ensure_ascii=False, indent=1)
print('写出', outf)
