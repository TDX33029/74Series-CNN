#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-1_MEMORY 离线布局优化（纯几何，不碰 EDA）。
- 逐片从 footprint L##.#-W##.# 解析本体长(×1000/25.4)
- 焊盘半径 = pad 最长边/2
- 列内按 ideal_y 降序(上->下)排布，相邻中心距 = (L1+L2)/2 + GAP
- 网格搜索每列 top-y，目标 min Σ|chip_y - ideal_y|（排针偏差）
- 精确校验：同层不同网络焊盘真实间隙>=6mil、板框边距>=13.8mil、
  同层本体不重叠(>4mil^2)、列内本体间隙>=GAP
"""
import json, re, math, collections, sys

BOARD = 'tools/B03_batch/data/B03-1_MEMORY_board.json'
OUT = 'tools/B03_batch/plans/B03-1_MEMORY/layout.json'
X0, Y1 = 0.0, 0.0
X1, Y0 = 3937.0079, -3228.3465
EDGE = 13.8          # 比 strict_check 的 11.8 留 2mil 余量
CLEAR = 6.0
GAP = 12.0           # 目标本体间隙 12mil (用户要求 8~12)
SKIP = {'GND','VCC','+5V','+VLED','VLED','+3V3'}

def norm(n): return (n or '').upper()

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None,None)

def pad_r(p):
    pa = p.get('pad') or []
    return max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5

b = json.load(open(BOARD,encoding='utf-8'))
comps = {c['des']:c for c in b['comps']}
us = [c for c in b['comps'] if c['des'].startswith('U')]

# ---- 排针 ideal_y（与 pin_deviation.py 同逻辑）----
j = next(c for c in b['comps'] if c['des'].startswith('J'))
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:
        net_y[p['net']].append(p['y'])
net_y = {n:sum(v)/len(v) for n,v in net_y.items()}
ideal = {}
jn_cnt = {}
for c in us:
    jn = set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ideal[c['des']] = sum(net_y[n] for n in jn)/len(jn) if jn else c['y']
    jn_cnt[c['des']] = len(jn)

# ---- 逐片几何 ----
L = {}; W = {}; REL = {}
for c in us:
    d = c['des']
    L[d], W[d] = fpLW(c['fp'])
    REL[d] = [(p['x']-c['x'], p['y']-c['y'], pad_r(p), p.get('net') or '') for p in c['pins']]
    dylo = min(dy-r for _,dy,r,_ in REL[d]); dyhi = max(dy+r for _,dy,r,_ in REL[d])
    dxlo = min(dx-r for dx,_,r,_ in REL[d]); dxhi = max(dx+r for dx,_,r,_ in REL[d])
    L[d+'_ymin'] = Y0+EDGE - dylo
    L[d+'_ymax'] = Y1-EDGE - dyhi
    L[d+'_dxlo'] = dxlo; L[d+'_dxhi'] = dxhi

# ---- 列定义：x 调整使跨列焊盘间隙>=6 ----
# 列1 原 575/590 -> 统一 575；列2 原 1290/1300 -> 统一 1300
# 列1<->列2 x差=725 -> 焊盘间隙 725-2*347.45=30.1mil (安全)
COLS = [
    ('C1', 575.0, ['U4001','U4002']),
    ('C2', 1300.0,['U4003','U4004']),
    ('C3', 2010.0,['U4006','U4007']),
    ('C4', 2670.0,['U4034','U4027','U4028']),   # ideal: -770 > -1303.3 > -1305.3
    ('C5', 3065.0,['U4020']),
]

def place_column(x, order, top):
    """给定列顶芯片中心 top，返回 {des:(x,y)}；相邻中心距=(L1+L2)/2+GAP"""
    pos = {}; y = top
    for k,d in enumerate(order):
        if k>0:
            prev = order[k-1]
            y = pos[prev][1] - ((L[prev]+L[d])/2.0 + GAP)
        pos[d] = (x, y)
    return pos

def col_legal(pos):
    for d,(x,y) in pos.items():
        if y < L[d+'_ymin']-1e-6 or y > L[d+'_ymax']+1e-6:
            return False
    return True

def col_cost(pos):
    return sum(abs(y-ideal[d]) for d,(x,y) in pos.items())

# ---- 每列网格搜索 top-y ----
best_positions = {}
for cname,x,order in COLS:
    # top 的取值范围：使所有列内芯片都在合法 y 内
    # 用二分/枚举：top 从最上芯片的 ymax 往下扫
    top_hi = L[order[0]+'_ymax']
    # 最下芯片 y = top - sum(distances); 需 >= 其 ymin
    drops = sum((L[order[k-1]]+L[order[k]])/2.0+GAP for k in range(1,len(order)))
    top_lo = max(L[d+'_ymin']+sum((L[order[k-1]]+L[order[k]])/2.0+GAP for k in range(1,i+1))
                 for i,d in enumerate(order[1:],start=1)) if len(order)>1 else L[order[0]+'_ymin']
    # 上面 top_lo 取法对第1片也要考虑
    top_lo = max(top_lo, L[order[0]+'_ymin'])
    best = None
    t = math.ceil(top_hi)
    while t >= math.floor(top_lo):
        pos = place_column(x, order, float(t))
        if col_legal(pos):
            cst = col_cost(pos)
            if best is None or cst < best[0]-1e-9:
                best = (cst, float(t), pos)
        t -= 1.0
    assert best is not None, f'{cname} 无合法布局'
    best_positions[cname] = best
    print(f'{cname} x={x} order={order} top={best[1]:.1f} cost={best[0]:.1f}')
    for d,(xx,yy) in best[2].items():
        print(f'    {d:5s} y={yy:8.1f} ideal={ideal[d]:8.1f} dev={abs(yy-ideal[d]):7.1f} gapL={L[d]:6.1f}')

# ---- 组装 layout ----
layout = {}
for cname,_,_ in COLS:
    for d,(x,y) in best_positions[cname][2].items():
        layout[d] = {'x':round(x,2), 'y':round(y,2), 'rot':comps[d]['rot'], 'layer':comps[d].get('layer',1)}

# ---- 精确校验：所有 layer1 器件对(U/LED/J)焊盘间隙、本体、板框 ----
def check(layout):
    viol=[]
    # 构造本布局下所有 layer==1 器件的 pin 绝对坐标
    pins=[]
    for d,v in layout.items():
        c=comps[d]; dx0=v['x']-c['x']; dy0=v['y']-c['y']
        for dx,dy,r,net in REL[d]:
            pins.append((v['x']+dx, v['y']+dy, r, net, d))
    for c in b['comps']:
        if c['des'] in layout: continue
        if c.get('layer',1)!=1: continue
        for p in c['pins']:
            pins.append((p['x'],p['y'],pad_r(p),p.get('net') or '',c['des']))
    for i in range(len(pins)):
        x1,y1,r1,n1,d1=pins[i]
        for j2 in range(i+1,len(pins)):
            x2,y2,r2,n2,d2=pins[j2]
            if d1==d2: continue
            if n1 and n2 and n1==n2: continue
            g=math.hypot(x1-x2,y1-y2)-r1-r2
            if g<CLEAR-1e-6: viol.append(('GAP',d1,d2,round(g,2)))
    # 板框
    for x,y,r,net,d in pins:
        if d.startswith('J') and not d.startswith('LED'): continue
        if x-r<X0+11.8-1e-6 or x+r>X1-11.8+1e-6 or y-r<Y0+11.8-1e-6 or y+r>Y1-11.8+1e-6:
            viol.append(('EDGE',d,round(x,1),round(y,1)))
    # 本体同层重叠 + 列内间隙
    bodies={}
    for d,v in layout.items():
        w=W[d]; l=L[d]
        bodies[d]=(v['x']-w/2,v['y']-l/2,v['x']+w/2,v['y']+l/2)
    ds=list(bodies)
    for i in range(len(ds)):
        for k in range(i+1,len(ds)):
            a=bodies[ds[i]];bb=bodies[ds[k]] if False else bodies[ds[k]]
            ox=min(a[2],bb[2])-max(a[0],bb[0]);oy=min(a[3],bb[3])-max(a[1],bb[1])
            if ox>0 and oy>0 and ox*oy>4: viol.append(('BODY',ds[i],ds[k],round(ox*oy,1)))
    return viol

v=check(layout)
print('\n精确校验违规:',len(v))
for x in v[:20]: print('  ',x)

json.dump(layout,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('\n写出',OUT)

# 列内相邻本体间隙报告
print('\n=== 列内相邻本体间隙(目标8~12mil, 不满员可更大) ===')
for cname,x,order in COLS:
    pos=best_positions[cname][2]
    for i in range(1,len(order)):
        up,dn=order[i-1],order[i]
        d=abs(pos[up][1]-pos[dn][1])-(L[up]+L[dn])/2.0
        print(f'  {cname} {up}(y{pos[up][1]:.1f}) <-> {dn}(y{pos[dn][1]:.1f}): 本体间隙={d:.2f} mil')
