#!/usr/bin/env python3
"""B03-3_MEMORY 离线布局优化（模拟退火）。
只优化 9 片 U；LED/Q/R/RP/J/板框固定不动。
硬约束: 同层焊盘真实间隙>=6mil、本体重叠=0、板框边距>=11.8mil、列内本体间隙>=8mil。
目标: 排针y偏差最小 + 走线跨度最小 + 强连接靠拢 + 连接多的靠左 + 列内按理想y排序。
"""
import json, sys, math, re, random, copy, collections, os

BOARD = 'tools/B03_batch/data/B03-3_MEMORY_board.json'
OUT = os.environ.get('OPT_OUT','tools/B03_batch/plans/B03-3_MEMORY/_opt_result.json')
SKIP = {'GND','VCC','+5V','+VLED','VLED','+3V3'}
CLEAR = 6.0
EDGE = 11.8
GAP_MIN = 8.0

def norm(n): return (n or '').upper()
def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None,None)

b = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in b['comps']}
U = [d for d,c in comps.items() if d.startswith('U')]
FIX_LAYER1 = [c for c in b['comps'] if c['des'].startswith(('J','LED')) and c.get('layer')==1]

# 板框
poly = next(o['polygon'] for o in b['outline'] if o.get('polygon') and o['polygon'][0]=='R')
X0, Y1, W, H = float(poly[1]), float(poly[2]), float(poly[3]), float(poly[4])
X1, Y0 = X0+W, Y1-H

# 排针网络理想 y
j = next(c for c in comps.values() if c['des'].startswith('J'))
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:
        net_y[p['net']].append(p['y'])
net_y = {n: sum(v)/len(v) for n,v in net_y.items()}

# 每片 U 的数据
info = {}
for d in U:
    c = comps[d]
    L, Wc = fpLW(c['fp'])
    pads = []
    for p in c['pins']:
        pa = p.get('pad') or []
        r = max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        pads.append((p['x']-c['x'], p['y']-c['y'], r, p.get('net') or ''))
    # 去重 (px,py,r,net)
    pads = sorted(set(pads))
    xs = sorted(set(round(px,2) for px,_,_,_ in pads))
    ys = sorted(set(round(py,2) for _,py,_,_ in pads))
    rmax = max(r for _,_,r,_ in pads)
    rx = max(abs(px)+r for px,_,r,_ in pads)
    ry = max(abs(py)+r for _,py,r,_ in pads)
    ns = set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ideal = sum(net_y[n] for n in ns)/len(ns) if ns else c['y']
    info[d] = dict(L=L, W=Wc, pads=pads, px_rows=xs, py_grid=ys, r=rmax,
                   rx=rx, ry=ry, ideal=ideal, npin=len(ns), rot=c['rot'],
                   ymin=Y0+EDGE+ry, ymax=Y1-EDGE-ry)

# 固定对象层1焊盘（U 与 J/LED 的间隙检查）
fixpads = []
for c in FIX_LAYER1:
    for p in c['pins']:
        pa = p.get('pad') or []
        r = max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        fixpads.append((p['x'], p['y'], r, p.get('net') or '', c['des']))
FIX_XMIN = min(p[0]-p[2] for p in fixpads)
FIX_XMAX = max(p[0]+p[2] for p in fixpads)
import bisect
FIX_SORT = sorted(fixpads, key=lambda p:p[0])
FIX_XS = [p[0] for p in FIX_SORT]
FIX_RMAX = max(p[2] for p in fixpads)

# 芯片间连接权重
uw = collections.Counter()
net2u = collections.defaultdict(set)
for d in U:
    for p in comps[d]['pins']:
        if p['net'] and norm(p['net']) not in SKIP:
            net2u[p['net']].add(d)
for n, us in net2u.items():
    us = sorted(us)
    for a in range(len(us)):
        for bb in range(a+1,len(us)):
            uw[(us[a],us[bb])] += 1

# 预先构造每对芯片的 (rowdx, diffset, need) 以便快速计算最小焊盘间隙
PAIR = {}
for ii in range(len(U)):
    for jj in range(ii+1, len(U)):
        a, bb = U[ii], U[jj]
        ia, ib = info[a], info[bb]
        combos = []
        for px_a in ia['px_rows']:
            for px_b in ib['px_rows']:
                # dx + (px_b - px_a) 为两焊盘中心 x 距（dx = xb - xa）
                combos.append((px_b-px_a, (ia['r']+ib['r']+CLEAR)))
        diffs = sorted(set(round(pyb-pya,2) for pya in ia['py_grid'] for pyb in ib['py_grid']))
        PAIR[(a,bb)] = (combos, diffs)

def min_pad_gap_pair(a, bb, dx, dy):
    """返回该对芯片所有焊盘对的最小 (中心距 - r1 - r2)。"""
    combos, diffs = PAIR[(a,bb) if (a,bb) in PAIR else (bb,a)]
    sign = 1 if (a,bb) in PAIR else -1
    bestd = 1e9
    for rowdx, need in combos:
        gx = sign*dx + rowdx
        if abs(gx) >= need:
            continue
        rem2 = need*need - gx*gx
        # 最小 |dy + sign*diff|
        mg = 1e9
        for df in diffs:
            v = abs(dy + sign*df)
            if v < mg: mg = v
        if mg*mg < rem2:
            d = math.sqrt(gx*gx+mg*mg) - need + CLEAR
            if d < bestd: bestd = d
    return bestd

def body_overlap(a, bb, dx, dy):
    ia, ib = info[a], info[bb]
    # rot=90 => 本体宽=W(沿x), 长=L(沿y)
    ax, ay = 0.0, 0.0
    bx, by = dx, dy
    aw, ah = ia['W'], ia['L']
    bw, bh = ib['W'], ib['L']
    ox = min(ax+aw/2, bx+bw/2) - max(ax-aw/2, bx-bw/2)
    oy = min(ay+ah/2, by+bh/2) - max(ay-ah/2, by-bh/2)
    return ox*oy if ox>0 and oy>0 else 0.0

def violations(pos):
    """返回 (数量, 严重度) —— 只统计 U 相关违规。"""
    nv = 0; sev = 0.0
    for d in U:
        x, y = pos[d]
        iy = info[d]
        if y < iy['ymin']: nv+=1; sev += (iy['ymin']-y)
        if y > iy['ymax']: nv+=1; sev += (y-iy['ymax'])
        if x-iy['rx'] < X0+EDGE: nv+=1; sev += (X0+EDGE-(x-iy['rx']))
        if x+iy['rx'] > X1-EDGE: nv+=1; sev += ((x+iy['rx'])-(X1-EDGE))
        # 异层保守: U 焊盘右沿不得进入背面 SMD 带(x>=3410)，留 10mil 余量
        if x+iy['rx'] > 3400: nv+=1; sev += ((x+iy['rx'])-3400)*5
    for ii in range(len(U)):
        a = U[ii]
        for jj in range(ii+1,len(U)):
            bb = U[jj]
            dx = pos[bb][0]-pos[a][0]
            dy = pos[bb][1]-pos[a][1]
            if abs(dx) > info[a]['rx']+info[bb]['rx']+CLEAR+70 and abs(dy) > info[a]['ry']+info[bb]['ry']+CLEAR+70:
                continue
            g = min_pad_gap_pair(a, bb, dx, dy)
            if g < CLEAR:
                nv += 1; sev += (CLEAR-g)
            if body_overlap(a, bb, dx, dy) > 4:
                nv += 1; sev += 10
    # U 与固定层1焊盘：仅当 U 的焊盘 bbox 与固定焊盘 bbox 可能接近时才逐焊盘检查
    for d in U:
        x,y = pos[d]
        iy = info[d]
        lo = bisect.bisect_left(FIX_XS, x-iy['rx']-FIX_RMAX-CLEAR)
        hi = bisect.bisect_right(FIX_XS, x+iy['rx']+FIX_RMAX+CLEAR)
        if lo==hi:
            continue  # x 完全错开，不可能冲突
        for pxx,pyy,pr,pnet,pdes in FIX_SORT[lo:hi]:
            if abs(pyy-y) > iy['ry']+pr+CLEAR:
                continue
            for px,py,pr2,pnet2 in iy['pads']:
                gx = pxx-(x+px); gy = pyy-(y+py)
                need = pr+pr2+CLEAR
                if abs(gx) >= need or abs(gy) >= need:
                    continue
                dd = math.hypot(gx,gy) - pr - pr2
                if dd < CLEAR:
                    nv += 1; sev += (CLEAR-dd)
                    break
    return nv, sev

def pin_dev(pos):
    return sum(abs(pos[d][1]-info[d]['ideal']) for d in U)

def wire_span(pos):
    net_pts = collections.defaultdict(list)
    for c in b['comps']:
        if c['des'] in pos:
            x,y = pos[c['des']]
            ox,oy = comps[c['des']]['x'], comps[c['des']]['y']
            for p in c['pins']:
                if p['net'] and norm(p['net']) not in SKIP:
                    net_pts[p['net']].append((p['x']-ox+x, p['y']-oy+y))
        else:
            for p in c['pins']:
                if p['net'] and norm(p['net']) not in SKIP:
                    net_pts[p['net']].append((p['x'],p['y']))
    total = 0.0
    for n,pts in net_pts.items():
        if len(pts)<2: continue
        xs=[p[0] for p in pts]; ys=[p[1] for p in pts]
        total += (max(xs)-min(xs))+(max(ys)-min(ys))
    return total

def strong_cost(pos):
    c = 0.0
    for (a,bb),n in uw.items():
        if n>=3:
            dx = abs(pos[a][0]-pos[bb][0]); dy = abs(pos[a][1]-pos[bb][1])
            c += (dx+dy)*n
    return c

def order_penalty(pos):
    # 列内按理想 y 排序（上->下，理想 y 大的在上方/更大 y）
    pen = 0.0
    cols = collections.defaultdict(list)
    for d in U: cols[round(pos[d][0])].append(d)
    for x,cl in cols.items():
        cl.sort(key=lambda d:-pos[d][1])
        for i in range(len(cl)-1):
            if info[cl[i]]['ideal'] < info[cl[i+1]]['ideal']:
                pen += 50
    return pen

def cost(pos):
    nv, sev = violations(pos)
    if nv:
        return 1e8*nv + 1e5*sev
    pd = pin_dev(pos)
    ws = wire_span(pos)
    sc = strong_cost(pos)
    op = order_penalty(pos)
    left = sum(info[d]['npin']*pos[d][0] for d in U)
    gap_pen = 0.0
    cols = collections.defaultdict(list)
    for d in U: cols[round(pos[d][0])].append(d)
    for x,cl in cols.items():
        cl.sort(key=lambda d:-pos[d][1])
        for i in range(len(cl)-1):
            g = (pos[cl[i]][1]-pos[cl[i+1]][1]) - (info[cl[i]]['L']+info[cl[i+1]]['L'])/2
            if g < 10: gap_pen += (10-g)*300
    return pd + W_WIRE*ws + W_STRONG*sc + op + W_LEFT*left + gap_pen

COLS = [580, 900, 1290, 1620, 1985, 2300, 2500, 2640, 2900, 3040, 3175]
INIT = {}
for d in U:
    c = comps[d]
    INIT[d] = (float(c['x']), float(c['y']))

def random_state():
    pos = {}
    for d in U:
        x = random.choice(COLS)
        y = random.uniform(info[d]['ymin'], info[d]['ymax'])
        pos[d] = (float(x), y)
    return pos

def repair(pos):
    """列内消除重叠并夹到边界；尽量保持原 y 顺序。"""
    cols = collections.defaultdict(list)
    for d in U: cols[round(pos[d][0])].append(d)
    for x,cl in cols.items():
        cl.sort(key=lambda d:-pos[d][1])
        for i,d in enumerate(cl):
            iy = info[d]
            y = min(iy['ymax'], max(iy['ymin'], pos[d][1]))
            if i>0:
                prev = cl[i-1]
                need = (info[prev]['L']+iy['L'])/2 + GAP_MIN
                if y > pos[prev][1]-need:
                    y = pos[prev][1]-need
            pos[d] = (pos[d][0], y)
    # 自下而上再夹一次
    for x,cl in cols.items():
        cl.sort(key=lambda d:pos[d][1])
        for i,d in enumerate(cl):
            iy=info[d]
            y = max(iy['ymin'], pos[d][1])
            if i>0:
                below = cl[i-1]
                need = (info[below]['L']+iy['L'])/2 + GAP_MIN
                if y < pos[below][1]+need:
                    y = pos[below][1]+need
            pos[d]=(pos[d][0], min(y,iy['ymax']))
    return pos

if os.environ.get('DEBUG_CHECK'):
    pos = json.load(open(os.environ['DEBUG_CHECK'], encoding='utf-8'))
    pos = {d:(float(v['x']),float(v['y'])) for d,v in pos.items()}
    print('viol=', violations(pos))
    for ii in range(len(U)):
        for jj in range(ii+1,len(U)):
            a,bb = U[ii],U[jj]
            dx = pos[bb][0]-pos[a][0]; dy = pos[bb][1]-pos[a][1]
            g = min_pad_gap_pair(a,bb,dx,dy)
            if g < 20:
                print(f'{a}<->{bb}: dx={dx:.1f} dy={dy:.1f} minpadgap={g:.2f} bodyov={body_overlap(a,bb,dx,dy):.0f}')
    sys.exit(0)

seed = int(sys.argv[1]) if len(sys.argv)>1 else 20261121
iters = int(sys.argv[2]) if len(sys.argv)>2 else 60000
W_WIRE = float(os.environ.get('W_WIRE','0.012'))
W_STRONG = float(os.environ.get('W_STRONG','0.02'))
W_LEFT = float(os.environ.get('W_LEFT','0.0025'))
random.seed(seed)

# 初始：原始坐标（已可行），以及列内排序修正
cur = copy.deepcopy(INIT)
cur = repair(cur)
cc = cost(cur)
best = copy.deepcopy(cur); bc = cc
for restart in range(3):
    if restart == 0:
        cur = copy.deepcopy(INIT)
    else:
        cur = random_state()
    cur = repair(cur)
    cc = cost(cur)
    T0, TE = 3000.0, 1.0
    for it in range(iters):
        T = T0*(TE/T0)**(it/iters)
        new = copy.deepcopy(cur)
        op = random.random()
        d = random.choice(U)
        if op < 0.35:
            # y 扰动
            step = random.choice([8,25,60,150,400,900])*random.uniform(-1,1)
            new[d] = (new[d][0], new[d][1]+step)
        elif op < 0.65:
            # 换列
            new[d] = (float(random.choice(COLS)), new[d][1])
        elif op < 0.82:
            # 直接设到理想 y 附近
            new[d] = (new[d][0], info[d]['ideal']+random.uniform(-120,120))
        else:
            # 与另一片交换位置
            e = random.choice(U)
            if e!=d:
                new[d],new[e] = new[e],new[d]
        new = repair(new)
        nc = cost(new)
        if nc < cc or random.random() < math.exp((cc-nc)/max(T,1e-9)):
            cur,cc = new,nc
            if nc < bc:
                best,bc = copy.deepcopy(new),nc
    print(f'restart {restart}: cur={cc:.1f} best={bc:.1f}', flush=True)

print('最终 cost=',round(bc,1),'pin_dev=',round(pin_dev(best),1),'wire=',round(wire_span(best)),
      'viol=',violations(best),'order=',order_penalty(best))
cols = collections.defaultdict(list)
for d in U: cols[round(best[d][0])].append(d)
for x in sorted(cols):
    cl = sorted(cols[x], key=lambda d:-best[d][1])
    seg=[]
    for i,d in enumerate(cl):
        seg.append(f'{d}@{best[d][1]:.1f}')
        if i+1<len(cl):
            e=cl[i+1]
            g=(best[d][1]-best[e][1])-(info[d]['L']+info[e]['L'])/2
            seg.append(f'[gap={g:.1f}]')
    print(f'x={x}: '+' '.join(seg))
out = {d:{'x':round(best[d][0],1),'y':round(best[d][1],1),'rot':info[d]['rot'],'layer':1} for d in U}
json.dump(out, open(OUT,'w',encoding='utf-8'), ensure_ascii=False, indent=1)
print('写出',OUT)
