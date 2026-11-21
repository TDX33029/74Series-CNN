#!/usr/bin/env python3
"""确定性放置：保持原始列分配与列内顺序，仅按物理极限修复列内 y 间隙。
用法: python -I place_baseline.py <board.json> <out_layout.json> [mode]
mode=orig(默认) 保留原顺序; mode=sort 列内按排针理想 y 排序(水平芯片置底)
"""
import json, re, collections, sys

BOARD, OUT = sys.argv[1], sys.argv[2]
MODE = sys.argv[3] if len(sys.argv) > 3 else 'orig'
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
BY0 = BY1 - float(poly[4])

chips = [c for c in board['comps'] if c['des'].startswith('U')]
info = {}
for c in chips:
    m = re.search(r'L([\d.]+)-W([\d.]+)', c['fp'] or '')
    L = float(m.group(1)) * 1000 / 25.4; W = float(m.group(2)) * 1000 / 25.4
    rot = abs(c.get('rot', 0)) % 180
    bhy = (L / 2) if rot == 90 else (W / 2)
    pads = [(p['x'] - c['x'], p['y'] - c['y'], pad_r(p)) for p in c['pins']]
    phy = max([abs(dy) + r for dx, dy, r in pads], default=0)
    info[c['des']] = dict(bhy=bhy, phy=phy, horiz=(rot == 0))

# 排针理想 y
j = next(c for c in board['comps'] if c['des'].startswith('J'))
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:
        net_y[p['net']].append(p['y'])
net_y = {n: sum(v) / len(v) for n, v in net_y.items()}
ideal = {}
for c in chips:
    ns = set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ideal[c['des']] = sum(net_y[n] for n in ns) / len(ns) if ns else None

COLS = [386.3, 951.1, 1666.2, 2231.0, 2634.6, 3024.8, 3412.7]
colby = {x: [] for x in COLS}
for c in chips:
    x = min(COLS, key=lambda v: abs(v - round(c['x'])))
    colby[x].append(c['des'])

for x in COLS:
    if MODE == 'sort':
        def sk(d):
            # 理想 y 越接近 0 越靠上；越负(越低)越靠下；水平芯片置底
            v = ideal[d] if ideal[d] is not None else -50
            return (1 if info[d]['horiz'] else 0, -v)
        colby[x].sort(key=sk)
    else:
        colby[x].sort(key=lambda d: -comps[d]['y'])

XFIX = {'U7073': 985.0, 'U7098': 1800.0}
out = {}
for x in COLS:
    cl = colby[x]
    if not cl:
        continue
    n = len(cl)
    # 顶锚点按首片焊盘顶留边；底部留 2mil 安全余量(11.8+2)
    top = -12.0 - info[cl[0]]['phy']
    bot_limit = BY0 + 13.8 + info[cl[-1]]['phy']
    avail = top - bot_limit
    # 相邻两片中心最小间距：本体半长和 与 焊盘纵向外沿和 取大
    span_req = 0.0
    steps = []
    for i in range(1, n):
        a, b = cl[i - 1], cl[i]
        step = max(info[a]['bhy'] + info[b]['bhy'], info[a]['phy'] + info[b]['phy'])
        steps.append(step)
        span_req += step
    gap = min(12.0, (avail - span_req) / max(n - 1, 1))
    cy = top
    for i, d in enumerate(cl):
        if i > 0:
            cy -= steps[i - 1] + gap
        c = comps[d]
        out[d] = {'x': XFIX.get(d, x), 'y': round(cy, 1), 'rot': c['rot'], 'layer': c.get('layer', 1)}
    print(f'x={x} gap={gap:.2f}: ' + ' '.join(f'{d}@{out[d]["y"]:.0f}' for d in cl))

json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('写出', OUT, len(out))
