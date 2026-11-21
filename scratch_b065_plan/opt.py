#!/usr/bin/env python3
"""B06-5_CONV2 离线布局优化（纯本地，不碰EDA）
- 竖列 7 个: x 中心 [400,848,1306,1750,2194,2638,3098]，容量 [4,3,3,3,3,3,3]
- 水平底部 6 片: 保持原 x/y 不动
- 列内按排针理想 y 排序（无理想 y 者用强连接邻居的理想 y 均值）
- 目标: 排针偏差(1.0) + 靠左偏好(80) + 强连接(0.06) + 间隙奖励
- 硬约束: 板框内 / 不与底部水平芯片焊盘冲突 / 列内本体间隙>=8mil
"""
import json,re,collections,math,random,copy,sys

BOARD='D:/Document/tempPrj/74Series-CNN/tools/B06_batch/data/B06-5_CONV2_board.json'
OUT='D:/Document/tempPrj/74Series-CNN/tools/B06_batch/plans/B06-5_CONV2/layout.json'
b=json.load(open(BOARD,encoding='utf-8'))
comps={c['des']:c for c in b['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)

def pad_hw(c):
    xs=[]
    for p in c['pins']:
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        xs += [p['x']-r-c['x'], p['x']+r-c['x']]
    return max(max(xs),-min(xs))
def pad_vh(c):
    ys=[]
    for p in c['pins']:
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        ys += [p['y']-r-c['y'], p['y']+r-c['y']]
    return max(max(ys),-min(ys))

Us=[c for c in b['comps'] if c['des'].startswith('U')]
Udes=[c['des'] for c in Us]
L={d:fpLW(comps[d]['fp'])[0] for d in Udes}
HW={d:pad_hw(comps[d]) for d in Udes}
VH={d:pad_vh(comps[d]) for d in Udes}
ROT={d:comps[d]['rot'] for d in Udes}
LAY={d:comps[d]['layer'] for d in Udes}
HORIZ={d for d in Udes if abs(comps[d]['rot'])%180==0}

# 排针理想 y
j=next(c for c in b['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
ideal={};jc={}
for d in Udes:
    jn=set(p['net'] for p in comps[d]['pins'] if p['net'] in net_y)
    jc[d]=len(jn)
    ideal[d]=sum(net_y[n] for n in jn)/len(jn) if jn else None

# 强连接
uw=collections.Counter();net2u=collections.defaultdict(set)
for d in Udes:
    for p in comps[d]['pins']:
        if p['net'] and norm(p['net']) not in SKIP:net2u[p['net']].add(d)
for n,us in net2u.items():
    us=sorted(us)
    for i in range(len(us)):
        for k in range(i+1,len(us)):uw[(us[i],us[k])]+=1

# 伪理想 y（用于无排针连接芯片的排序）
neighbors=collections.defaultdict(list)
for (x,y),n in uw.items():
    if n>=4:
        neighbors[x].append((y,n));neighbors[y].append((x,n))
pseudo={}
for d in Udes:
    if ideal[d] is not None:pseudo[d]=ideal[d];continue
    vals=[(ideal[nb]*w,w) for nb,w in neighbors[d] if ideal[nb] is not None]
    if vals:pseudo[d]=sum(v*w for v,w in vals)/sum(w for v,w in vals)
    else:pseudo[d]=-1600.0

# 水平芯片固定焊盘范围（y 顶、底、x 范围）
HPAD=[]
for d in HORIZ:
    c=comps[d]
    HPAD.append((d, c['x']-HW[d], c['x']+HW[d], c['y']+VH[d], c['y']-VH[d]))

COLS=[400.0,848.0,1306.0,1750.0,2194.0,2638.0,3098.0]
CAP=[4,3,3,3,3,3,3]
VERT=[d for d in Udes if d not in HORIZ]
GAP=11.0
DEBUG=False

def place(assign,offs):
    ys={};gaps={}
    for ci,col in enumerate(assign):
        if not col:continue
        col=sorted(col,key=lambda d:-pseudo[d])
        y1=-13.0-VH[col[0]]-offs[ci]
        ys[col[0]]=y1
        for i in range(1,len(col)):
            prev,cur=col[i-1],col[i]
            y1-=(L[prev]+L[cur])/2+GAP
            ys[cur]=y1
        gaps[ci]=GAP
        # 板框底部
        bot=min(ys[d]-VH[d] for d in col)
        if bot < -3216.0:
            if DEBUG:print('FAIL bottom col',ci,col,'bot',round(bot,1))
            return None,None
        # 与底部水平芯片的焊盘冲突（x 重叠时需 y 错开>=8）
        px0=COLS[ci]-max(HW[d] for d in col)
        px1=COLS[ci]+max(HW[d] for d in col)
        for (hd,hx0,hx1,htop,hbot) in HPAD:
            if px1>hx0 and px0<hx1:
                if bot < htop+8:   # 竖直芯片底沿需高于水平芯片顶沿>=8mil
                    if DEBUG:print('FAIL horizontal col',ci,col,'bot',round(bot,1),'vs',hd,'htop',round(htop,1),'px',round(px0),round(px1),'hx',round(hx0),round(hx1))
                    return None,None
    return ys,gaps

def cost(assign,offs,ys):
    xof={d:COLS[ci] for ci,col in enumerate(assign) for d in col}
    c=0.0
    for d in Udes:
        if ideal[d] is not None and d in ys:
            c+=abs(ys[d]-ideal[d])*1.0
    for ci,col in enumerate(assign):
        for d in col:
            c+=jc[d]*ci*80.0
    for (x,y),n in uw.items():
        if n>=4 and x in xof and y in xof:
            dist=abs(xof[x]-xof[y])+abs(ys[x]-ys[y])
            c+=dist*n*0.06
    return c

def total_cost(assign,offs):
    r=place(assign,offs)
    if r[0] is None:return None,None,None
    return cost(assign,offs,r[0]),r[0],r[1]

# 初始: 保留每片当前列 (按 x 最近列), 水平排除
DEBUG=True
INIT=[[] for _ in COLS]
for d in VERT:
    x0=comps[d]['x']
    ci=min(range(7),key=lambda k:abs(COLS[k]-x0))
    INIT[ci].append(d)
# 校正容量: A 可4, 其余3; 当前 B=2, U8031 x=770 归 B =>3
# 打印初始
print('INIT counts',[len(c) for c in INIT])
for ci,col in enumerate(INIT):print('  col',ci,sorted(col,key=lambda d:-pseudo[d]))

random.seed(20261121)
cur=copy.deepcopy(INIT);coffs=[0.0]*7
cc,cys,cg=total_cost(cur,coffs)
if cc is None:
    print('INIT invalid');sys.exit(1)
bestc=cc;best=copy.deepcopy(cur);bestoff=list(coffs);bestys=cys;bestg=cg
ITERS=300000
for it in range(ITERS):
    T=8000.0*(2.0/8000.0)**(it/ITERS)
    new=copy.deepcopy(cur);noff=list(coffs)
    op=random.random()
    if op<0.75:
        ci,k=random.sample(range(7),2)
        if new[ci] and len(new[k])<CAP[k]:
            d=new[ci].pop(random.randrange(len(new[ci])))
            new[k].append(d)
    else:
        ci=random.randrange(7)
        noff[ci]=random.uniform(0,40)
    nc,nys,ng=total_cost(new,noff)
    if nc is None:continue
    if nc<cc or random.random()<math.exp((cc-nc)/T):
        cur,cc,coffs,cys,cg=new,nc,noff,nys,ng
        if nc<bestc:
            bestc=nc;best=copy.deepcopy(new);bestoff=list(noff);bestys=nys;bestg=ng

print('\nBEST cost=%.0f (init %.0f)'%(bestc,cc))
print('列分配(上->下):')
for ci,col in enumerate(best):
    col=sorted(col,key=lambda d:-pseudo[d])
    print('  x=%.0f off=%.1f:'%(COLS[ci],bestoff[ci])+' '.join('%s@%.0f'%(d,bestys[d]) for d in col))

out={}
for ci,col in enumerate(best):
    for d in col:
        out[d]={'x':COLS[ci],'y':round(bestys[d],1),'rot':ROT[d],'layer':LAY[d]}
# 水平芯片保持原坐标（不写入 layout.json）
json.dump(out,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUT,'entries',len(out))
