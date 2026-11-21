#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B08-1_FC1 完整阶段A+B 离线布局生成器（纯离线，不触碰 EDA）。"""
import json, re, sys
from collections import defaultdict

BOARD = 'tools/B08_batch/data/B08-1_FC1_board.json'
OUT   = 'tools/B08_batch/plans/B08-1_FC1/layout.json'

b = json.load(open(BOARD, encoding='utf-8'))
COM = {c['des']: c for c in b['comps']}
def nets(x):
    return set(p.get('net') for p in x.get('pins', []) if p.get('net'))
COMMON = {'GND', '+5V', '+VLED', 'VCC', 'VDD'}

# ----------------------------------------------------------------------------
# 阶段B: LED / Q / R / RP
# ----------------------------------------------------------------------------
# 21 LED = 18 个 122 节距 + 2 个 192 跨组距；数据组16 + 控制组4 + 电源1
DATA_LEDS = [
    'LED_FC1_BYTE0',
    'LED_FC1_ACC10', 'LED_FC1_ACC11', 'LED_FC1_ACC12', 'LED_FC1_ACC13',
    'LED_FC1_ACC14', 'LED_FC1_ACC15', 'LED_FC1_ACC16', 'LED_FC1_ACC20',
    'LED_FC1_ACC22', 'LED_FC1_ACC24', 'LED_FC1_ACC25', 'LED_FC1_ACC26',
    'LED_FC1_ACC27', 'LED_FC1_ACC28', 'LED_FC1_ACC31',
]
CTRL_LEDS = ['LED_RQ_SAT0', 'LED_RQ_SAT1', 'LED_RQ_SAT2', 'LED_RQ_SAT3']
POWER_LED = 'LEDP1'
assert len(DATA_LEDS) + len(CTRL_LEDS) + 1 == 21

Y_TOP = -560.0
PITCH = 122.0
GROUP = 192.0
LED_X = 3846.0
Q_X = 3535.0
R2_X = 3455.0   # 信号(10k)电阻，靠左；与Q焊盘净距≈11.8mil，与最右U列TH焊盘净距>19mil
R1_X = 3615.0   # +VLED(1k)电阻，靠右；与Q焊盘净距≈11.7mil

led_order = DATA_LEDS + CTRL_LEDS + [POWER_LED]
led_y = {}
y = Y_TOP
for i, des in enumerate(DATA_LEDS):
    led_y[des] = y
    y -= PITCH
y -= (GROUP - PITCH)          # 数据组 -> 控制组 跨组距192
for des in CTRL_LEDS:
    led_y[des] = y
    y -= PITCH
y -= (GROUP - PITCH)          # 控制组 -> 电源组 跨组距192
led_y[POWER_LED] = y
assert abs(led_y[POWER_LED] - (-3140.0)) < 0.01, led_y[POWER_LED]

# 网表配对：每个非电源 LED -> 1Q + 2R（严格按 net 连通）
leds = [c for c in b['comps'] if c['des'].startswith('LED') and c['des'] != 'LEDP1']
qs = [c for c in b['comps'] if c['des'].startswith('Q')]
rs = [c for c in b['comps'] if c['des'].startswith('R') and not c['des'].startswith('RP')]
pair = {}
for led in leds:
    sig = {n for n in nets(led) if n not in COMMON}
    mq = [q['des'] for q in qs if nets(q) & sig]
    mr = [r['des'] for r in rs if nets(r) & sig]
    assert len(mq) == 1 and len(mr) == 1, (led['des'], mq, mr)
    q = COM[mq[0]]
    other = nets(q) - nets(led) - COMMON
    mr2 = [r['des'] for r in rs if nets(r) & other and r['des'] != mr[0]]
    assert len(mr2) == 1, (led['des'], mr2)
    # 区分 1k(+VLED) 与 10k(信号)
    r_a, r_b = mr[0], mr2[0]
    if '+VLED' in nets(COM[r_b]):
        r1k, r10k = r_b, r_a
    else:
        r1k, r10k = r_a, r_b
    pair[led['des']] = {'Q': mq[0], 'R1k': r1k, 'R10k': r10k}
assert len(set(v['Q'] for v in pair.values())) == 20
assert len(set(v['R1k'] for v in pair.values()) | set(v['R10k'] for v in pair.values())) == 40

# ----------------------------------------------------------------------------
# 阶段A: 33 U 分 9 列
# ----------------------------------------------------------------------------
COLS = [385, 777, 1169, 1561, 1953, 2345, 2737, 3137, 3545]
COUNTS = [4, 4, 4, 4, 4, 4, 3, 3, 3]
assert sum(COUNTS) == 33

# 功能分组分配（强连接相邻；高片仅放3片列以免垂直空间不足）
COL_ASSIGN = [
    ['U16001', 'U16002', 'U16003', 'U16004'],          # C1 PDIP-14 累加链
    ['U16005', 'U16006', 'U16007', 'U16008'],          # C2 S17 控制/SAT
    ['U16009', 'U16010', 'U16012', 'U16013'],          # C3 S17 QVAL/B01
    ['U16014', 'U16015', 'U16016', 'U16017'],          # C4 S17 B23/BYTE
    ['U16018', 'U16019', 'U9087', 'U9089'],            # C5 S17 REQ + S09
    ['U9090', 'U9091', 'U9092', 'U9095'],              # C6 S09 BM/SUM
    ['U9096', 'U9097', 'U9098'],                       # C7 S09 PDIP-20
    ['U9100', 'U9105', 'U9106'],                       # C8 S09 OUT
    ['U16011', 'U9107', 'U9108'],                      # C9 三片PDIP-20
]
assert sorted(u for col in COL_ASSIGN for u in col) == sorted(c['des'] for c in b['comps'] if c['des'].startswith('U'))

# 排针理想 y（排除电源网络）
jp = defaultdict(list)
for p in COM['J20701']['pins']:
    n = p.get('net')
    if n and n not in COMMON and not n.startswith('UNCONNECTED'):
        jp[n].append(float(p['y']))
def ideal_y(des):
    ns = [n for n in nets(COM[des]) if n in jp]
    ys = [yy for n in ns for yy in jp[n]]
    return sum(ys)/len(ys) if ys else -1620.0

# 几何量（rot=90）
def geo(des):
    c = COM[des]
    xs = [p['x'] - c['x'] for p in c['pins']]
    ys0 = [p['y'] - c['y'] for p in c['pins']]
    r = max(max(p['pad'][1], p['pad'][2])/2 for p in c['pins'])
    m = re.search(r'L([\d.]+)-W([\d.]+)', c['fp'])
    L = float(m.group(1))*1000/25.4
    W = float(m.group(2))*1000/25.4
    # rot=90 后：pad dx' = -dy0, pad dy' = dx0
    ey = max(abs(v) for v in xs) + r      # 焊盘 y 半跨度
    ex = max(abs(v) for v in ys0) + r     # 焊盘 x 半跨度
    return {'L': L, 'W': W, 'ey': ey, 'ex': ex, 'r': r}

X_LO, X_HI = 0.0, 3937.0079
Y_LO, Y_HI = -3228.3465, 0.0
EDGE = 11.8

layout = {}
gaps_report = []
# LED / Q / R / RP 先写入
for des, yy in led_y.items():
    layout[des] = {'x': LED_X, 'y': round(yy, 2), 'rot': 0, 'layer': 1}
for des, info in pair.items():
    yy = led_y[des]
    layout[info['Q']]   = {'x': Q_X,  'y': round(yy, 2), 'rot': 90, 'layer': 2}
    layout[info['R10k']]= {'x': R2_X, 'y': round(yy, 2), 'rot': 90, 'layer': 2}
    layout[info['R1k']] = {'x': R1_X, 'y': round(yy, 2), 'rot': 90, 'layer': 2}
layout['RP1'] = {'x': Q_X, 'y': round(led_y[POWER_LED], 2), 'rot': 90, 'layer': 2}

# U 列内按排针理想 y 排序（上 -> 下 = 理想 y 大 -> 小），再求 y 坐标
for ci, (x, names) in enumerate(zip(COLS, COL_ASSIGN)):
    names_sorted = sorted(names, key=lambda d: (-ideal_y(d), d))
    G = {d: geo(d) for d in names_sorted}
    emax = max(G[d]['ey'] for d in names_sorted)
    ymax = Y_HI - EDGE - 2.0 - emax   # 2mil 安全余量，避免 -11.8 边界浮点误判
    ymin = Y_LO + EDGE + 2.0 + emax
    avail = ymax - ymin
    def span(g):
        return sum((G[names_sorted[i]]['L'] + G[names_sorted[i+1]]['L'])/2 for i in range(len(names_sorted)-1)) + (len(names_sorted)-1)*g
    g = 12.0
    while g > 4.0 and span(g) > avail:
        g -= 0.1
    assert span(g) <= avail, (ci, avail, span(g))
    pos = [ymax]
    for i in range(len(names_sorted)-1):
        step = (G[names_sorted[i]]['L'] + G[names_sorted[i+1]]['L'])/2 + g
        pos.append(pos[-1] - step)
    assert pos[-1] >= ymin - 0.5, (ci, pos[-1], ymin)
    for d, yy in zip(names_sorted, pos):
        layout[d] = {'x': float(x), 'y': round(yy, 2), 'rot': 90, 'layer': 1}
    gaps_report.append((x, len(names_sorted), round(g, 2),
                        [round(pos[i]-pos[i+1] - (G[names_sorted[i]]['L']+G[names_sorted[i+1]]['L'])/2, 2)
                         for i in range(len(pos)-1)], names_sorted))

json.dump(layout, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('wrote', OUT, 'entries =', len(layout))
print('\nU columns (x, n, gap, gaps, order):')
for r in gaps_report:
    print(' ', r)
print('\nLED y:', [(d, led_y[d]) for d in led_order])
print('Q/R/RP examples:', {k: layout[k] for k in list(pair.values())[0].values()})
print('RP1:', layout['RP1'])
