#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""连续坐标模拟退火: 从原板出发, 消除所有U本体/焊盘重叠, 满足同列间隙>=8, 兼顾排针对齐。"""
import json, re, math, collections, random, copy, sys

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/B06_batch/data/B06-4_CONV2_board.json'
OUT = ROOT + '/tools/B06_batch/plans/B06-4_CONV2/layout.json'
board = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in board['comps']}
SKIP = {'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n): return (n or '').upper()

YMAX, YMIN = -11.8, -3216.55
XMIN, XMAX = 300.0, 3400.0
EDGE = 6.0          # 焊盘间隙硬下限(留余量)
COL_GAP = 8.0       # 同列本体间隙目标下限

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (800,254)

info = {}
for d, c in comps.items():
    if not d.startswith('U'): continue
    L, W = fpLW(c['fp']); rot = abs(c.get('rot',0))%180
    hy = L/2 if rot==90 else W/2
    hx = W/2 if rot==90 else L/2
    pinoff = [(p['x']-c['x'], p['y']-c['y'],
               (max(p['pad'][1],p['pad'][2])/2 if len(p.get('pad') or [])>=3 else 31.5),
               p['net'] or '') for p in c['pins']]
    hw = max(abs(a)+r for a,b,r,n in pinoff)
    vh = max(abs(b)+r for a,b,r,n in pinoff)
    info[d] = dict(x=c['x'], y=c['y'], rot=c.get('rot',0), layer=c.get('layer',1),
                   L=L, W=W, hy=hy, hx=hx, hw=hw, vh=vh,
                   nets=set(p['net'] for p in c['pins'] if p['net'] and norm(p['net']) not in SKIP),
                   pinoff=pinoff)
chips = list(info)

# 排针理想 y
j = next(c for c in board['comps'] if c['des'].startswith('J'))
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP: net_y[p['net']].append(p['y'])
net_y = {n:sum(v)/len(v) for n,v in net_y.items()}
for d in chips:
    ns = info[d]['nets'] & set(net_y)
    info[d]['npin'] = len(ns)
    info[d]['ideal'] = (sum(net_y[n] for n in ns)/len(ns)) if ns else info[d]['y']
    info[d]['hasJ'] = bool(ns)
# 连接权重
uw = collections.Counter(); net2u = collections.defaultdict(set)
for d in chips:
    for n in info[d]['nets']: net2u[n].add(d)
for n,us in net2u.items():
    us=sorted(us)
    for i in range(len(us)):
        for k in range(i+1,len(us)): uw[(us[i],us[k])]+=1

# 预抽取 pin 绝对偏移
PO = {d: info[d]['pinoff'] for d in chips}

def violations(P, detail=False):
    """P: {d:(x,y)} -> (penalty_count, detail_list)。本体/焊盘/越界/同列间隙"""
    bad = []
    ds = list(P)
    for i in range(len(ds)):
        a = ds[i]; xa,ya = P[a]; ia=info[a]
        # 越界
        if xa-ia['hw'] < XMIN or xa+ia['hw'] > XMAX or ya+ia['vh'] > YMAX or ya-ia['vh'] < YMIN:
            bad.append((a,'edge',0))
        for k in range(i+1, len(ds)):
            b = ds[k]; xb,yb = P[b]; ib=info[b]
            dx = xb-xa; dy = yb-ya
            # 本体矩形
            if abs(dx) < ia['hx']+ib['hx'] and abs(dy) < ia['hy']+ib['hy']:
                ox = ia['hx']+ib['hx']-abs(dx); oy = ia['hy']+ib['hy']-abs(dy)
                if ox*oy > 4:
                    bad.append((a,b,'body',round(ox*oy))); continue
            # 焊盘(逐点, x剪枝)
            if abs(dx) > ia['hw']+ib['hw']+EDGE: continue
            if ia['nets'] & ib['nets']: continue
            hit=False
            for ax,ay,ar,an in PO[a]:
                for bx,by,br,bn in PO[b]:
                    if an and bn and an==bn: continue
                    ddx=(xa+ax)-(xb+bx); ddy=(ya+ay)-(yb+by)
                    lim=ar+br+EDGE
                    if ddx*ddx+ddy*ddy < lim*lim: hit=True;break
                if hit:break
            if hit: bad.append((a,b,'pad',0))
            # 同列间隙(x很近视为同列)
            if abs(dx) < 340:
                need = ia['hy']+ib['hy']+COL_GAP
                if abs(dy) < need:
                    bad.append((a,b,'colgap',round(need-abs(dy))))
    return (len(bad), bad) if detail else len(bad)

def soft(P):
    c = 0.0
    for d in chips:
        x,y = P[d]
        w = 3 if info[d]['hasJ'] else 1
        c += abs(y-info[d]['ideal'])*info[d]['npin']*w
        c += info[d]['npin']*x*0.30
    for (a,b),n in uw.items():
        if n>=4:
            c += (abs(P[a][0]-P[b][0])+abs(P[a][1]-P[b][1]))*n*1.0
    return c

PW = 200000.0
def cost(P): return soft(P) + violations(P)*PW

# 初始: 原板
P = {d:(float(info[d]['x']), float(info[d]['y'])) for d in chips}
print('原板违规=', violations(P))
if violations(P, True)[1]:
    for b in violations(P,True)[1][:16]: print('  ',b)

random.seed(20260821)
best = dict(P); bestc = cost(P); bestv = violations(P)
cur = dict(P); curc = bestc
ITERS = 300000
T0, TE = 300000.0, 100.0
acc=0
for it in range(ITERS):
    T = T0*(TE/T0)**(it/ITERS)
    new = dict(cur)
    d = random.choice(chips)
    x,y = new[d]
    op = random.random()
    if op < 0.5:
        x += random.gauss(0, 60); y += random.gauss(0, 60)
    elif op < 0.8:
        x += random.uniform(-200,200); y += random.uniform(-200,200)
    else:
        # 对齐到某列锚点或理想y
        x = random.choice([450,865,1265,1668,1900,2085,2513,3078]) + random.uniform(-30,30)
        y = info[d]['ideal'] + random.uniform(-120,120)
    x = min(XMAX-info[d]['hw'], max(XMIN+info[d]['hw'], x))
    y = min(YMAX-info[d]['vh'], max(YMIN+info[d]['vh'], y))
    new[d] = (x,y)
    nc = cost(new)
    if nc < curc or random.random() < math.exp((curc-nc)/T):
        cur, curc = new, nc; acc+=1
        nv = violations(new)
        if nc < bestc or (nv==0 and bestv>0):
            best, bestc, bestv = new, nc, nv
    if bestv==0 and it%20000==0:
        print(f'  it{it} 已找到0违规解 cost={bestc:.0f}')

print(f'退火完成 acc={acc} best_cost={bestc:.0f} best_viol={bestv}')
bd = violations(best, True)[1]
for b in bd[:20]: print('  REMAIN',b)
# 输出
out={}
for d in chips:
    out[d]=dict(x=round(best[d][0],1), y=round(best[d][1],1), rot=info[d]['rot'], layer=info[d]['layer'])
json.dump(out, open(OUT,'w',encoding='utf-8'), ensure_ascii=False, indent=1)
print('写出',OUT)
# 列聚类
xs = sorted(set(round(best[d][0]/100)*100 for d in chips))
print('x分布:', collections.Counter(round(best[d][0]/100)*100 for d in chips))
