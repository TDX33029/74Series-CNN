#!/usr/bin/env python3
"""B04-3_CONV1 板专用离线布局优化器（快速版）。
- 只改 U 芯片 x/y（rot/layer 保持原值）；固定对象(J/LED/Q/R/RP/板框)完全不动。
- 硬约束与 check_all_overlap.py / simulate.py 同口径：本体不重叠、焊盘铜箔不重叠、
  异层焊盘过近、焊盘越界；水平芯片置列底避让。
- 目标：排针对齐(×npin) + 连接多靠左 + 强连接相邻 + 间隙奖励。
用法: python -I optimize_local.py <board.json> <out_layout.json> [iters]
"""
import json, re, math, random, copy, collections, sys

BOARD, OUT = sys.argv[1], sys.argv[2]
ITERS = int(sys.argv[3]) if len(sys.argv) > 3 else 50000

board = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in board['comps']}
SKIP = {'GND', 'VCC', '+5V', '+VLED', 'VLED', '+3V3'}
def norm(n): return (n or '').upper()

def pad_r(p):
    pa = p.get('pad')
    if isinstance(pa, (list, tuple)) and len(pa) >= 3:
        return max(float(pa[1]), float(pa[2])) / 2
    return 31.5

poly = next(o['polygon'] for o in board['outline'] if o.get('polygon') and o['polygon'][0] == 'R')
BX0, BY1 = float(poly[1]), float(poly[2])
BX1, BY0 = BX0 + float(poly[3]), BY1 - float(poly[4])
MG = 11.8

chips = [c for c in board['comps'] if c['des'].startswith('U')]
info = {}
for c in chips:
    d = c['des']
    m = re.search(r'L([\d.]+)-W([\d.]+)', c['fp'] or '')
    L = float(m.group(1)) * 1000 / 25.4 if m else 800.0
    W = float(m.group(2)) * 1000 / 25.4 if m else 200.0
    rot = abs(c.get('rot', 0)) % 180
    bhx, bhy = (W / 2, L / 2) if rot == 90 else (L / 2, W / 2)
    pads = [(p['x'] - c['x'], p['y'] - c['y'], pad_r(p)) for p in c['pins']]
    phx = max([abs(dx) + r for dx, dy, r in pads], default=0)
    phy = max([abs(dy) + r for dx, dy, r in pads], default=0)
    info[d] = dict(bhx=bhx, bhy=bhy, pads=pads, phx=phx, phy=phy,
                   rot=c['rot'], layer=c.get('layer', 1),
                   horiz=(rot == 0))

# 固定器件几何 + pad bbox（含层）
fgeo = []
for c in board['comps']:
    if c['des'].startswith('U'):
        continue
    pads = [(p['x'], p['y'], pad_r(p)) for p in c['pins']]
    if not pads:
        continue
    px0 = min(a[0] - a[2] for a in pads); px1 = max(a[0] + a[2] for a in pads)
    py0 = min(a[1] - a[2] for a in pads); py1 = max(a[1] + a[2] for a in pads)
    if px1 < BX0 - 100 or px0 > BX1 + 100 or py1 < BY0 - 100 or py0 > BY1 + 100:
        continue
    m = re.search(r'L([\d.]+)-W([\d.]+)', c['fp'] or '')
    body = None
    if m:
        L = float(m.group(1)) * 1000 / 25.4; W = float(m.group(2)) * 1000 / 25.4
        rot = abs(c.get('rot', 0)) % 180
        bhx, bhy = (W / 2, L / 2) if rot == 90 else (L / 2, W / 2)
        body = (c['x'] - bhx, c['y'] - bhy, c['x'] + bhx, c['y'] + bhy)
    fgeo.append(dict(des=c['des'], layer=c.get('layer', 1), pads=pads, body=body,
                     px0=px0, px1=px1, py0=py0, py1=py1))

j = next(c for c in board['comps'] if c['des'].startswith('J'))
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:
        net_y[p['net']].append(p['y'])
net_y = {n: sum(v) / len(v) for n, v in net_y.items()}
ideal, npin = {}, {}
for c in chips:
    d = c['des']
    ns = set(p['net'] for p in c['pins'] if p['net'] in net_y)
    npin[d] = len(ns)
    ideal[d] = sum(net_y[n] for n in ns) / len(ns) if ns else None

uw = collections.Counter()
net2u = collections.defaultdict(set)
for c in chips:
    for p in c['pins']:
        if p['net'] and norm(p['net']) not in SKIP:
            net2u[p['net']].add(c['des'])
for n, us in net2u.items():
    us = sorted(us)
    for i in range(len(us)):
        for k in range(i + 1, len(us)):
            uw[(us[i], us[k])] += 1

COLS = [386.3, 951.1, 1666.2, 2231.0, 2634.6, 3024.8, 3412.7]
def col_x_for(d):
    if d == 'U7073': return 985.0
    if d == 'U7098': return 1800.0
    return None

def is_horizontal(d):
    return info[d]['horiz']

def sk(d):
    v = ideal[d] if ideal[d] is not None else -50
    return (1 if is_horizontal(d) else 0, v)

def body_pad_conflict(d1, x1, y1, d2, x2, y2):
    a, b = info[d1], info[d2]
    # bbox 预过滤
    if abs(x1 - x2) > a['phx'] + b['phx'] + 8 or abs(y1 - y2) > a['phy'] + b['phy'] + 8:
        return False
    if a['layer'] == b['layer']:
        ox = min(x1 + a['bhx'], x2 + b['bhx']) - max(x1 - a['bhx'], x2 - b['bhx'])
        oy = min(y1 + a['bhy'], y2 + b['bhy']) - max(y1 - a['bhy'], y2 - b['bhy'])
        if ox > 0 and oy > 0 and ox * oy > 4:
            return True
    for dx1, dy1, r1 in a['pads']:
        ax, ay = x1 + dx1, y1 + dy1
        for dx2, dy2, r2 in b['pads']:
            bx, by = x2 + dx2, y2 + dy2
            if (ax - bx) ** 2 + (ay - by) ** 2 < (r1 + r2 - 2) ** 2:
                return True
    return False

def chip_fixed_conflict(d, x, y, f):
    a = info[d]
    # pad bbox 预过滤
    if (x + a['phx'] < f['px0'] - 2 or x - a['phx'] > f['px1'] + 2 or
            y + a['phy'] < f['py0'] - 2 or y - a['phy'] > f['py1'] + 2):
        return False
    if a['layer'] == f['layer']:
        if f['body']:
            ox = min(x + a['bhx'], f['body'][2]) - max(x - a['bhx'], f['body'][0])
            oy = min(y + a['bhy'], f['body'][3]) - max(y - a['bhy'], f['body'][1])
            if ox > 0 and oy > 0 and ox * oy > 4:
                return True
        for dx, dy, r in a['pads']:
            ax, ay = x + dx, y + dy
            for fx, fy, fr in f['pads']:
                if (ax - fx) ** 2 + (ay - fy) ** 2 < (r + fr - 2) ** 2:
                    return True
    else:
        for dx, dy, r in a['pads']:
            ax, ay = x + dx, y + dy
            for fx, fy, fr in f['pads']:
                dd = (ax - fx) ** 2 + (ay - fy) ** 2
                if dd < 88 ** 2 and dd < (r + fr - 2) ** 2:
                    return True
    return False

def board_ok(d, x, y):
    a = info[d]
    return (x - a['phx'] >= BX0 + MG and x + a['phx'] <= BX1 - MG and
            y - a['phy'] >= BY0 + MG and y + a['phy'] <= BY1 - MG)

def place(cols, gap_cap=12.0):
    ys, gaps = {}, {}
    for x in COLS:
        cl = cols[x]
        n = len(cl)
        if n == 0:
            gaps[x] = gap_cap
            continue
        top = -15 - info[cl[0]]['phy']
        span_req = sum(2 * info[d]['bhy'] for d in cl) - info[cl[0]]['bhy'] - info[cl[-1]]['bhy']
        avail = top - (BY0 + MG + info[cl[-1]]['phy'])
        gap = min(gap_cap, (avail - span_req) / max(n - 1, 1)) if n > 1 else gap_cap
        if gap < 0:
            return None, None
        gaps[x] = gap
        cy = top
        for i, d in enumerate(cl):
            if i > 0:
                cy -= info[cl[i - 1]]['bhy'] + info[d]['bhy'] + gap
            ys[d] = cy
    return ys, gaps

def full_pos(cols, ys):
    return {d: (col_x_for(d) or x, ys[d]) for x in COLS for d in cols[x]}

def conflicts_count(pos):
    ds = list(pos)
    conf = 0
    for i, d1 in enumerate(ds):
        x1, y1 = pos[d1]
        if not board_ok(d1, x1, y1):
            conf += 100
        for f in fgeo:
            if chip_fixed_conflict(d1, x1, y1, f):
                conf += 10
        for k in range(i + 1, len(ds)):
            d2 = ds[k]
            if body_pad_conflict(d1, x1, y1, d2, pos[d2][0], pos[d2][1]):
                conf += 1
    return conf

def objective(pos, cols, gaps):
    c = 0.0
    for chip in chips:
        d = chip['des']
        x, y = pos[d]
        if ideal[d] is not None:
            c += abs(y - ideal[d]) * npin[d] * 3
        c += npin[d] * x * 0.5
    for (a, b), n in uw.items():
        if n >= 4:
            xa, ya = pos[a]; xb, yb = pos[b]
            c += (abs(xa - xb) + abs(ya - yb)) * n * 3
    for x in COLS:
        if cols[x]:
            c += max(0, 12 - gaps[x]) * 100 * len(cols[x])
    return c

# ---------- 初始 ----------
INIT = {x: [] for x in COLS}
for c in chips:
    x0 = round(c['x'])
    x = min(COLS, key=lambda v: abs(v - x0))
    INIT[x].append(c['des'])
for x in COLS:
    # 初始保留原列内顺序（原 y 从上到下），冲突最少；排序交给 SA 逐步探索
    INIT[x].sort(key=lambda d: -comps[d]['y'])

cur = copy.deepcopy(INIT)
ys, g = place(cur)
if ys is None:
    print('INIT place invalid'); sys.exit(1)
pos = full_pos(cur, ys)
cconf = conflicts_count(pos)
ccost = objective(pos, cur, g)
best = None
bestconf = cconf
if cconf == 0:
    best = (copy.deepcopy(cur), ccost)
print(f'初始: 冲突={cconf} cost={ccost:.0f}', flush=True)

random.seed(2026)
T0, Tend = 20000.0, 5.0
for it in range(ITERS):
    T = T0 * (Tend / T0) ** (it / ITERS)
    new = copy.deepcopy(cur)
    op = random.random()
    if op < 0.45:
        x = random.choice(COLS)
        if len(new[x]) >= 2:
            a, b = random.sample(range(len(new[x])), 2)
            new[x][a], new[x][b] = new[x][b], new[x][a]
    elif op < 0.75:
        x1, x2 = random.sample(COLS, 2)
        if new[x1]:
            d = new[x1].pop(random.randrange(len(new[x1])))
            new[x2].append(d); new[x2].sort(key=sk)
    elif op < 0.9:
        xi = random.randrange(len(COLS) - 1)
        x1, x2 = COLS[xi], COLS[xi + 1]
        if new[x1] and new[x2]:
            a = random.randrange(len(new[x1])); b = random.randrange(len(new[x2]))
            new[x1][a], new[x2][b] = new[x2][b], new[x1][a]
    else:
        x = random.choice(COLS)
        if len(new[x]) >= 2:
            a, b = random.sample(range(len(new[x])), 2)
            d = new[x].pop(a); new[x].insert(b, d)
    nys, ng = place(new)
    if nys is None:
        continue
    npos = full_pos(new, nys)
    nconf = conflicts_count(npos)
    if nconf > 0 and random.random() < 0.95:
        continue
    ncost = objective(npos, new, ng)
    delta = ncost - ccost
    try:
        accept_prob = math.exp(-delta / T) if delta > 0 else 1.0
    except OverflowError:
        accept_prob = 1.0
    if (nconf, ncost) < (cconf, ccost) or random.random() < accept_prob:
        cur, cconf, ccost = new, nconf, ncost
        if nconf == 0 and (best is None or ncost < best[1]):
            best = (copy.deepcopy(new), ncost)
    if it and it % 10000 == 0:
        print(f'  it={it} 当前冲突={cconf} cost={ccost:.0f} 已找到零冲突={best is not None}', flush=True)

if best is None:
    print('警告: 未找到零冲突解，输出当前最优尝试解', flush=True)
    best = (copy.deepcopy(cur), ccost)

bcols, bcost = best
ys, g = place(bcols)
bpos = full_pos(bcols, ys)
bconf = conflicts_count(bpos)
print(f'最佳: 冲突={bconf} cost={bcost:.0f}')
for x in COLS:
    print(f'  x={x} gap={g[x]:.1f}: ' + ' '.join(f'{d}@{ys[d]:.0f}' for d in bcols[x]))

out = {}
for chip in chips:
    d = chip['des']
    x, y = bpos[d]; c = comps[d]
    out[d] = {'x': round(x, 1), 'y': round(y, 1), 'rot': c['rot'], 'layer': c.get('layer', 1)}
json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('写出', OUT, 'entries', len(out))
