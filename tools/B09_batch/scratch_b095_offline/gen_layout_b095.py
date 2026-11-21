#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B09-5_FC2 完整阶段 A+B 离线布局生成器（纯离线，不碰 EDA）。

阶段A：28片U分8列、全部 rot90/layer1；列内按排针理想y排序，本体间隙自适应
       （保证同层U-U焊盘净距 >= 12mil 规划余量）；列距410mil保证跨列水平净距>=10mil。
阶段B：LED单列 x=3845.5，21灯（8数据+12控制+1电源）节距122/跨组192；
       Q/R/RP 背面 layer2 rot90，严格按 board.json 的 net 连通配对。
"""
import json, re, sys
from collections import defaultdict

BOARD = 'tools/B09_batch/data/B09-5_FC2_board.json'
OUT = 'tools/B09_batch/plans/B09-5_FC2/layout.json'

b = json.load(open(BOARD, encoding='utf-8'))
cm = {c['des']: c for c in b['comps']}

# ---------- 几何工具 ----------
def fpL(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return float(m.group(1)) * 1000 / 25.4

# ---------- 排针理想 y ----------
SKIP = {'GND', 'VCC', '+5V', '+VLED', 'VLED', '+3V3'}
j = next(c for c in b['comps'] if c['des'].startswith('J'))
jn = defaultdict(list)
for p in j['pins']:
    if p.get('net') and p['net'].upper() not in SKIP:
        jn[p['net']].append(float(p['y']))
jnavg = {k: sum(v) / len(v) for k, v in jn.items()}

# ---------- U 几何 ----------
ugeo = {}
for des, c in cm.items():
    if not des.startswith('U'):
        continue
    L = fpL(c['fp'])
    padr = max(max(p['pad'][1], p['pad'][2]) / 2 for p in c['pins'])
    maxdy = max(abs(p['x'] - c['x']) for p in c['pins'])   # rot90后pad中心y半跨
    xhalf = max(abs(p['y'] - c['y']) for p in c['pins']) + padr  # rot90后横向半宽
    jnets = set(p['net'] for p in c['pins'] if p['net'] in jnavg)
    iy = sum(jnavg[n] for n in jnets) / len(jnets) if jnets else -2000.0
    ugeo[des] = dict(L=L, maxdy=maxdy, xhalf=xhalf, padr=padr, nj=len(jnets), iy=iy)

# ---------- 8 列分配 ----------
COLS = [
    ['U9333', 'U9203', 'U9204'],                         # C1 3片 大封装高nJ
    ['U9201', 'U16206', 'U9202', 'U9206'],               # C2 4片
    ['U16205', 'U9222', 'U9235', 'U9233'],               # C3 4片
    ['U9208', 'U9234', 'U9207', 'U9226'],                # C4 4片
    ['U9218', 'U9230', 'U9236'],                         # C5 3片
    ['U9209', 'U9210', 'U9225'],                         # C6 3片
    ['U9309', 'U9310', 'U9313'],                         # C7 3片 同族
    ['U9314', 'U9217', 'U9221', 'U9229'],                # C8 4片
]
COLX = [380.0, 790.0, 1200.0, 1610.0, 2020.0, 2430.0, 2840.0, 3250.0]
PAD_EDGE = 15.0
Y_TOP = -PAD_EDGE
Y_BOT = -3228.3465 + PAD_EDGE

all_u = [d for col in COLS for d in col]
assert len(all_u) == 28 and len(set(all_u)) == 28, 'U分配数/重复错误'
assert set(all_u) == {d for d in cm if d.startswith('U')}, 'U集合不符'

# 自适应本体间隙：同层相邻U焊盘净距 >= 12mil 余量
def body_gap(d1, d2):
    a, c = ugeo[d1], ugeo[d2]
    need = 12.0 + a['maxdy'] + c['maxdy'] + a['padr'] + c['padr'] - (a['L'] + c['L']) / 2
    return max(10.0, need)

layout = {}
u_report = []
for ci, (members, cx) in enumerate(zip(COLS, COLX)):
    ms = sorted(members, key=lambda d: -ugeo[d]['iy'])   # ideal y 降序=上到下
    n = len(ms)
    ys = [ugeo[d]['iy'] for d in ms]
    for i in range(1, n):                                 # 前向：保证相邻间隙
        need = ys[i-1] - (ugeo[ms[i-1]]['L'] + ugeo[ms[i]]['L']) / 2 - body_gap(ms[i-1], ms[i])
        if ys[i] > need:
            ys[i] = need
    for i in range(n-2, -1, -1):                          # 后向
        need = ys[i+1] + (ugeo[ms[i]]['L'] + ugeo[ms[i+1]]['L']) / 2 + body_gap(ms[i], ms[i+1])
        if ys[i] < need:
            ys[i] = need
    top_limit = Y_TOP - ugeo[ms[0]]['maxdy'] - ugeo[ms[0]]['padr']
    bot_limit = Y_BOT + ugeo[ms[-1]]['maxdy'] + ugeo[ms[-1]]['padr']
    span = ys[0] - ys[-1]
    if span > top_limit - bot_limit:
        sys.exit('列 C%d 跨度 %.1f > 可用 %.1f' % (ci+1, span, top_limit - bot_limit))
    lo = bot_limit - ys[-1]
    hi = top_limit - ys[0]
    shift = lo if lo > 0 else (hi if hi < 0 else 0.0)
    ys = [round(y + shift, 2) for y in ys]
    for i in range(1, n):
        g = ys[i-1] - ys[i] - (ugeo[ms[i-1]]['L'] + ugeo[ms[i]]['L']) / 2
        assert g >= body_gap(ms[i-1], ms[i]) - 0.02, 'C%d 间隙不足' % (ci+1)
    for d, y in zip(ms, ys):
        layout[d] = dict(x=cx, y=y, rot=90, layer=1)
    u_report.append((ci+1, cx, ms, ys, [body_gap(ms[i], ms[i+1]) for i in range(n-1)]))

# ---------- LED 分组与 y ----------
DATA = [
    'LED_FC2_ACC24', 'LED_FC2_SAT_FLAG',
    'LED_INDEX31_LO_N', 'LED_INDEX399_LO_N', 'LED_INDEX_PE_N',
    'LED_NEURON31_LO_N',
    'LED_RQ_SAT_ANY', 'LED_RQ_SAT_POS',
]
CTRL = [
    'LED_ADD_SEL0', 'LED_CNT_RESET_N', 'LED_FC2_BUSY_N',
    'LED_FC2_REQ_BUSY', 'LED_FC2_REQ_START', 'LED_MAC_EN',
    'LED_MEM_STAT_NCE', 'LED_MEM_STAT_NOE', 'LED_NEURON_EN',
    'LED_NEURON_PE_N', 'LED_RQ_FC_SEL_N', 'LED_RQ_Q_LOAD',
]
assert len(DATA) == 8 and len(CTRL) == 12
assert set(DATA + CTRL + ['LEDP1']) == {d for d in cm if d.startswith('LED')}

LED_X, Q_X, R_SIG_X, R_VLED_X = 3845.5, 3535.0, 3467.0, 3603.0

def nets(d):
    return [p.get('net') for p in cm[d]['pins'] if p.get('net')]

# net 连通配对
qs = [d for d in cm if d.startswith('Q')]
rs = [d for d in cm if d.startswith('R') and not d.startswith('RP')]
rps = [d for d in cm if d.startswith('RP')]
used_q, used_r = set(), set()
led_pair = {}
for led in DATA + CTRL:
    nA, nB = nets(led)[0], nets(led)[1]
    cq = [q for q in qs if q not in used_q and nets(q)[2] == nA]
    assert len(cq) == 1, (led, 'Q', cq)
    q = cq[0]; used_q.add(q)
    qbase = nets(q)[0]
    rv = [r for r in rs if r not in used_r and '+VLED' in nets(r) and nB in nets(r)]
    rg = [r for r in rs if r not in used_r and qbase in nets(r)]
    assert len(rv) == 1 and len(rg) == 1, (led, 'R', rv, rg)
    led_pair[led] = (q, rv[0], rg[0])
    used_r.add(rv[0]); used_r.add(rg[0])
assert len(used_q) == 20 and len(used_r) == 40
assert not (set(qs) - used_q) and not (set(rs) - used_r)

led_y = {}
y = -560.0
for led in DATA:
    led_y[led] = y; y -= 122.0
y -= 70.0                      # 192-122 跨组
for led in CTRL:
    led_y[led] = y; y -= 122.0
y -= 70.0                      # 跨组
led_y['LEDP1'] = y
assert abs(y + 3140.0) < 0.01, y

for led in DATA + CTRL:
    ly = led_y[led]
    q, rv, rg = led_pair[led]
    layout[led] = dict(x=LED_X, y=ly, rot=0, layer=1)
    layout[q] = dict(x=Q_X, y=ly, rot=90, layer=2)
    layout[rg] = dict(x=R_SIG_X, y=ly, rot=90, layer=2)
    layout[rv] = dict(x=R_VLED_X, y=ly, rot=90, layer=2)
layout['LEDP1'] = dict(x=LED_X, y=led_y['LEDP1'], rot=0, layer=1)
for rp in rps:
    layout[rp] = dict(x=Q_X, y=led_y['LEDP1'], rot=90, layer=2)

# ---------- 写出 ----------
assert len(layout) == 28 + 21 + 20 + 40 + 1 == 110, len(layout)
assert not any(d.startswith('J') for d in layout)
json.dump(layout, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('wrote', OUT, 'entries=', len(layout))

print('\n=== U 列 ===')
for ci, cx, ms, ys, gs in u_report:
    print('C%d x=%.0f n=%d 间隙=%s' % (ci, cx, len(ms), ','.join('%.1f' % g for g in gs)))
    print('   ' + ' '.join('%s(%.1f,nJ%d)' % (d, y, ugeo[d]['nj']) for d, y in zip(ms, ys)))

print('\n=== 跨列水平净距(需>=10) ===')
for i in range(len(COLX)-1):
    xh1 = max(ugeo[d]['xhalf'] for d in COLS[i])
    xh2 = max(ugeo[d]['xhalf'] for d in COLS[i+1])
    print('C%d->C%d dx=%.0f xhalf=%.1f+%.1f 净距=%.1f' % (
        i+1, i+2, COLX[i+1]-COLX[i], xh1, xh2, COLX[i+1]-COLX[i]-xh1-xh2))

print('\n=== LED 配对表 ===')
for led in DATA + CTRL:
    q, rv, rg = led_pair[led]
    grp = '数据' if led in DATA else '控制'
    print('%-18s y=%7.0f %s Q=%-7s R_SIG=%-7s R_VLED=%-7s' % (
        led, led_y[led], grp, q, rg, rv))
print('LEDP1 y=%.0f RP1' % led_y['LEDP1'])
