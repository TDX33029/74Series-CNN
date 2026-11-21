#!/usr/bin/env python3
"""B04-1_CONV1 离线布局优化：模拟退火，排针对齐优先，兼顾走线跨度。
纯离线，读取阶段1数据包，不碰 EDA。
用法: python -I opt.py <board.json> <out_layout.json> [iters]
"""
import json, sys, re, random, math, copy, collections

board = json.load(open(sys.argv[1], encoding='utf-8'))
outf = sys.argv[2]
ITERS = int(sys.argv[3]) if len(sys.argv) > 3 else 300000

COLS = [450, 845, 1220, 1600, 1980, 2366, 2756, 3141, 3535]
SKIP = {'GND', 'VCC', '+5V', '+VLED', 'VLED', '+3V3'}
def norm(n): return (n or '').upper()
def body_L(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return float(m.group(1)) * 1000 / 25.4 if m else 800
def pad_hw(c):
    xs = []
    for p in c['pins']:
        pa = p.get('pad') or []
        r = max(pa[1], pa[2]) / 2 if len(pa) >= 3 else 31.5
        xs += [p['x'] - r - c['x'], p['x'] + r - c['x']]
    return max(max(xs), -min(xs))
def pad_vh(c):
    ys = []
    for p in c['pins']:
        pa = p.get('pad') or []
        r = max(pa[1], pa[2]) / 2 if len(pa) >= 3 else 31.5
        ys += [p['y'] - r - c['y'], p['y'] + r - c['y']]
    return max(max(ys), -min(ys))

comps = {c['des']: c for c in board['comps']}
chips = [c['des'] for c in board['comps'] if c['des'].startswith('U')]
L = {d: body_L(comps[d]['fp']) for d in chips}
HW = {d: pad_hw(comps[d]) for d in chips}
VH = {d: pad_vh(comps[d]) for d in chips}

# 排针网络理想 y
j = next(c for c in board['comps'] if c['des'].startswith('J'))
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:
        net_y[p['net']].append(p['y'])
net_y = {n: sum(v) / len(v) for n, v in net_y.items()}
ideal, npin = {}, {}
for d in chips:
    ns = set(p['net'] for p in comps[d]['pins'] if p['net'] in net_y)
    ideal[d] = sum(net_y[n] for n in ns) / len(ns) if ns else None
    npin[d] = len(ns)

# 芯片间连接权重
uw = collections.Counter(); net2u = collections.defaultdict(set)
for d in chips:
    for p in comps[d]['pins']:
        if p['net'] and norm(p['net']) not in SKIP:
            net2u[p['net']].add(d)
for n, us in net2u.items():
    us = sorted(us)
    for a in range(len(us)):
        for b in range(a + 1, len(us)):
            uw[(us[a], us[b])] += 1

OUT = {'U7122', 'U7123', 'U14011'}  # LED 侧输出级

# 真实指标所需的网络点（固定对象绝对坐标 + U 芯片相对中心偏移）
net_fixed = collections.defaultdict(list)
net_u = collections.defaultdict(list)
for c in board['comps']:
    des = c['des']
    for p in c['pins']:
        n = p['net']
        if not n or norm(n) in SKIP: continue
        if des.startswith('U'):
            net_u[n].append((des, p['x'] - c['x'], p['y'] - c['y']))
        else:
            net_fixed[n].append((p['x'], p['y']))
ALLNETS = list(set(list(net_fixed) + list(net_u)))

def real_metrics(xof, ys):
    pd = 0.0
    for d in chips:
        if ideal[d] is not None:
            pd += abs(ys[d] - ideal[d])
    ws = 0.0
    for n in ALLNETS:
        pts = list(net_fixed.get(n, []))
        for des, dx, dy in net_u.get(n, []):
            pts.append((xof[des] + dx, ys[des] + dy))
        if len(pts) < 2: continue
        xs = [p[0] for p in pts]; yy = [p[1] for p in pts]
        ws += (max(xs) - min(xs)) + (max(yy) - min(yy))
    return pd, ws

# 列顶锚点（保留原列 y 基准，避免跨列冲突）
COL_TOP = {}
for x in COLS:
    cl = [d for d in chips if round(comps[d]['x']) == x]
    if cl: COL_TOP[x] = max(comps[d]['y'] for d in cl)

def place(cols):
    ys = {}; gaps = {}
    for x in COLS:
        cl = cols[x]; n = len(cl)
        if n == 0: gaps[x] = 12; continue
        sumL = sum(L[d] for d in cl)
        if sumL + 0.5 * (n - 1) > 3216: return None, None
        gap = min(12.0, (3216 - sumL) / max(n - 1, 1)) if n > 1 else 12.0
        gaps[x] = gap
        cy = COL_TOP.get(x, -200)
        cy = min(cy, -8 - L[cl[0]] / 2)
        span = sum(L[d] for d in cl) + gap * (n - 1)
        bottom = cy - span + L[cl[0]] / 2
        if bottom < -3218:
            cy += (-3218 - bottom)
            cy = min(cy, -8 - L[cl[0]] / 2)
        for i, d in enumerate(cl):
            if i > 0: cy -= (L[cl[i - 1]] + L[d]) / 2 + gap
            ys[d] = cy
        if min(ys[d] - VH[d] for d in cl) < -3222: return None, None
    return ys, gaps

def conflict(ys, cols, verbose=False):
    pairs = []
    for xi in range(len(COLS) - 1):
        x1, x2 = COLS[xi], COLS[xi + 1]
        for d1 in cols[x1]:
            for d2 in cols[x2]:
                if (x2 - x1) < HW[d1] + HW[d2] + 6 and abs(ys[d1] - ys[d2]) < VH[d1] + VH[d2] + 6:
                    pairs.append((d1, d2, x2 - x1, HW[d1] + HW[d2] + 6,
                                  abs(ys[d1] - ys[d2]), VH[d1] + VH[d2] + 6))
    if verbose:
        for p in pairs:
            print(f'    CONFLICT {p[0]}(x{x1})<->{p[1]}: dx={p[2]:.0f} needx={p[3]:.0f} dy={p[4]:.0f} needy={p[5]:.0f}')
    return len(pairs) > 0

def proxy_cost(ys, gaps, cols, wpin):
    xof = {d: x for x in COLS for d in cols[x]}
    c = 0.0
    for d in chips:
        if ideal[d] is not None:
            c += abs(ys[d] - ideal[d]) * npin[d] * wpin
    for d in chips:
        c += npin[d] * xof[d] * 0.5
    for (a, b), n in uw.items():
        if n >= 4:
            c += (abs(xof[a] - xof[b]) + abs(ys[a] - ys[b])) * n * 3
    for d in OUT:
        c += (3535 - xof[d]) * 200
    for x in COLS:
        if cols[x]: c += max(0, 12 - gaps[x]) * 100 * len(cols[x])
    return c

INIT = {x: [] for x in COLS}
for d in chips: INIT[round(comps[d]['x'])].append(d)
# 列内必须按原始 y 降序(从上到下)，否则 place 会放错槽位
for x in COLS: INIT[x].sort(key=lambda d: -comps[d]['y'])
# 列内按排针理想 y 降序（None 视为底部）的初始解
SORTED = {x: [] for x in COLS}
for x in COLS:
    SORTED[x] = sorted(INIT[x], key=lambda d: (ideal[d] is None, -(ideal[d] if ideal[d] is not None else 0)))

configs = [
    (2026, 3.0, 'init'), (2027, 5.0, 'init'), (2028, 8.0, 'init'),
    (2029, 5.0, 'sorted'), (2030, 8.0, 'sorted'), (2031, 12.0, 'init'),
]
bests = []
for seed, wpin, itype in configs:
    random.seed(seed)
    cur = copy.deepcopy(INIT if itype == 'init' else SORTED)
    cys, cg = place(cur)
    if seed == 2026:
        for x in COLS:
            print(f'    INIT x={x}: ' + ' '.join(f'{d}(orig_y={comps[d]["y"]:.0f}->new={cys[d]:.0f})' for d in cur[x]))
    if cys is None:
        print(f'config seed={seed} {itype}: 初始解 place=None(容量/越界),跳过')
        continue
    if conflict(cys, cur, verbose=(seed == 2026)):
        print(f'config seed={seed} {itype}: 初始解跨列冲突,跳过')
        continue
    cc = proxy_cost(cys, cg, cur, wpin)
    bc, bb, bys, bg = cc, copy.deepcopy(cur), cys, cg
    T0, Tend = 50000.0, 10.0
    for it in range(ITERS):
        T = T0 * (Tend / T0) ** (it / ITERS)
        new = copy.deepcopy(cur)
        op = random.random()
        if op < 0.4:
            x = random.choice(COLS)
            if len(new[x]) >= 2:
                a, b = random.sample(range(len(new[x])), 2)
                new[x][a], new[x][b] = new[x][b], new[x][a]
        elif op < 0.75:
            xs = random.sample(COLS, 2)
            if new[xs[0]]:
                d = new[xs[0]].pop(random.randrange(len(new[xs[0]])))
                new[xs[1]].append(d)
        else:
            xi = random.randrange(len(COLS) - 1); x1, x2 = COLS[xi], COLS[xi + 1]
            if new[x1] and new[x2]:
                a = random.randrange(len(new[x1])); b = random.randrange(len(new[x2]))
                new[x1][a], new[x2][b] = new[x2][b], new[x1][a]
        ys, g = place(new)
        if ys is None or conflict(ys, new): continue
        nc = proxy_cost(ys, g, new, wpin)
        if nc < cc or random.random() < math.exp((cc - nc) / T):
            cur, cc = new, nc
            if nc < bc: bc, bb, bys, bg = nc, copy.deepcopy(new), ys, g
    xof = {d: x for x in COLS for d in bb[x]}
    pd, ws = real_metrics(xof, bys)
    print(f'config seed={seed} wpin={wpin} {itype}: proxy={bc:.0f} pin_dev={pd:.0f} wire_span={ws:.0f}')
    cand = {}
    for d in chips:
        xd = next(x for x in COLS if d in bb[x])
        cand[d] = {'x': xd, 'y': round(bys[d], 1), 'rot': comps[d]['rot'], 'layer': comps[d]['layer']}
    json.dump(cand, open(outf.replace('.json', f'_cand{seed}.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    bests.append((pd, ws, seed, bb, bys, bg, cand))

# 对称评分：两项指标相对基线归一化后加总，越小越好
def score(t):
    return t[0] / 23384.0 + t[1] / 361713.0
bests.sort(key=score)
pd, ws, seed, bb, bys, bg, out = bests[0]
print(f'\nSELECTED seed={seed} pin_dev={pd:.0f} wire_span={ws:.0f} score={score(bests[0]):.4f}')
for x in COLS:
    print(f'  x={x} gap={bg[x]:.1f}: ' + ' '.join(f'{d}@{bys[d]:.0f}' for d in bb[x]))
json.dump(out, open(outf, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('写出', outf)
