#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B09-6_FC2 完整阶段 A+B 离线布局生成（纯离线，不碰 EDA）。
阶段A: 21 U 分 7 列, 全 rot90/layer1, 逐片按 footprint 解析本体与焊盘外沿,
       列内按排针理想 y 排序, 保证同层 U-U 焊盘净距 >= 10 mil。
阶段B: 21 LED 正面单列 x=3845.5, 节距122/跨组192; 20 Q + 40 R + 1 RP 背面
       layer2 严格按网表 net 连通配对。
输出: tools/B09_batch/plans/B09-6_FC2/layout.json
"""
import json, re, math, collections, sys

BOARD = 'tools/B09_batch/data/B09-6_FC2_board.json'
OUT = 'tools/B09_batch/plans/B09-6_FC2/layout.json'
b = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in b['comps']}
SKIP = {'GND', 'VCC', '+5V', '+VLED', 'VLED', '+3V3'}

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

# ---------- 基础几何 ----------
GEO = {}
for des, c in comps.items():
    if not des.startswith('U'):
        continue
    L, Wd = fpLW(c['fp'])
    r = max((max(p['pad'][1], p['pad'][2])/2) if len(p.get('pad') or [])>=3 else 31.5 for p in c['pins'])
    # rot90 后: 焊盘 y 外沿 = 原 x 偏移最大值 + r; 焊盘 x 外沿 = 原 y 偏移最大值 + r
    ey = max(abs(p['x']-c['x']) for p in c['pins']) + r
    ex = max(abs(p['y']-c['y']) for p in c['pins']) + r
    GEO[des] = dict(L=L, W=Wd, r=r, ey=ey, ex=ex, body=L/2)

# ---------- 排针理想 y ----------
j = next(c for c in b['comps'] if c['des'].startswith('J') and not c['des'].startswith('LED'))
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p.get('net') and p['net'].upper() not in SKIP:
        net_y[p['net']].append(p['y'])
net_y = {n: sum(v)/len(v) for n, v in net_y.items()}
ideal = {}
for des, c in comps.items():
    if not des.startswith('U'):
        continue
    jn = [p['net'] for p in c['pins'] if p.get('net') in net_y]
    ideal[des] = sum(net_y[n] for n in jn)/len(jn) if jn else None

# 无排针网络的芯片用其强连接邻居的理想 y 推算
for des in ideal:
    if ideal[des] is not None:
        continue
    nb = []
    for n, us in collections.defaultdict(set).items():
        pass
u_nets = collections.defaultdict(set)
for d, c in comps.items():
    if d.startswith('U'):
        for p in c['pins']:
            if p.get('net') and p['net'].upper() not in SKIP:
                u_nets[p['net']].add(d)
for d in ideal:
    if ideal[d] is not None:
        continue
    nb = []
    for n, us in u_nets.items():
        if d in us:
            for o in us - {d}:
                if ideal.get(o) is not None:
                    nb.append(ideal[o])
    ideal[d] = sum(nb)/len(nb) if nb else -2100.0

# ---------- 7 列分组（强连接对同列，J 连接多的靠左） ----------
COL_X = [430.0, 850.0, 1270.0, 1690.0, 2110.0, 2530.0, 2950.0]
COLUMNS = [
    ['U16211', 'U16209', 'U16207'],   # ACC 组1 (J=9/1/5) 强连接 11-09-07
    ['U16210', 'U16208', 'U9330'],    # ACC 组2 + 控制 (J=1/5/6) 强连接 10-08
    ['U9334', 'U9342', 'U9344'],      # 地址/索引组 (J=9/2/2)
    ['U9219', 'U9223', 'U9227'],      # 神经元链 A1 (J=6/2/2)
    ['U9231', 'U9311', 'U9315'],      # 神经元链 A2 (J=2/2/1)
    ['U9220', 'U9224', 'U9228'],      # 神经元链 B1 (J=1/0/0)
    ['U9232', 'U9312', 'U9316'],      # 神经元链 B2 (J=0/1/1)
]
assert sum(len(c) for c in COLUMNS) == 21
assert set(x for c in COLUMNS for x in c) == set(GEO)

# 板框 y 界
poly = next(o['polygon'] for o in b['outline'] if o.get('polygon'))
H = float(poly[4]); EDGE = 11.8
Y_TOP = -EDGE - 2.0      # y+r <= -11.8 (留2mil余量防舍入)
Y_BOT = -H + EDGE + 2.0  # y-r >= -H+11.8 (留2mil余量防舍入)

# ---------- 列内 y 排布 ----------
layout = {}
gap_report = []
for ci, (x, deslist) in enumerate(zip(COL_X, COLUMNS)):
    order = sorted(deslist, key=lambda d: ideal[d], reverse=True)  # 理想 y 大者在上
    k = len(order)
    # 相邻最小中心距: 同时满足 本体间隙>=14 与 焊盘净距>=12 (留真DRC余量)
    sep = []
    for a, bb in zip(order, order[1:]):
        ga, gb = GEO[a], GEO[bb]
        need_body = ga['body'] + gb['body'] + 14.0
        need_pad = ga['ey'] + gb['ey'] + 12.0
        sep.append(max(need_body, need_pad))
    # 自顶向下按最小中心距紧凑排列（保证本体/焊盘间隙，且必然装得下）
    ys = [min(ideal[order[0]], Y_TOP - GEO[order[0]]['ey'])]
    for i in range(1, k):
        ys.append(ys[i-1] - sep[i-1])
    # 整体平移到板内: 允许的 shift 区间 [lo-ys[-1], hi-ys[0]]
    lo = Y_BOT + GEO[order[-1]]['ey']   # 最下片中心下界
    hi = Y_TOP - GEO[order[0]]['ey']    # 最上片中心上界
    smin, smax = lo - ys[-1], hi - ys[0]
    assert smin <= smax, (order, ys, lo, hi, smin, smax)
    shift = 0.0 if smin <= 0 <= smax else (smin if smin > 0 else smax)
    ys = [v + shift for v in ys]
    for d, y in zip(order, ys):
        layout[d] = dict(x=x, y=round(y, 2), rot=90, layer=1)
    for i in range(k-1):
        g = (ys[i] - ys[i+1]) - (GEO[order[i]]['ey'] + GEO[order[i+1]]['ey'])
        gap_report.append((order[i], order[i+1], g))

# ---------- 阶段 B: LED ----------
DATA_ORDER = [
    'LED_FC2_ACC11','LED_FC2_ACC12','LED_FC2_ACC15','LED_FC2_ACC22','LED_FC2_ACC31',
    'LED_INDEX399_HI_N','LED_IMAGE_LAST',
    'LED_RQ_SAT0','LED_RQ_SAT1','LED_RQ_SAT2','LED_RQ_SAT3',
    'LED_RQ_SAT4','LED_RQ_SAT5','LED_RQ_SAT6','LED_RQ_SAT7','LED_RQ_SAT_POS',
]
CTRL_ORDER = ['LED_ADD_SEL0','LED_FC2_BUSY_N','LED_MEM_STAT_ACK','LED_RQ_Q_LOAD']
assert len(DATA_ORDER)+len(CTRL_ORDER)+1 == 21
assert set(DATA_ORDER+CTRL_ORDER+['LEDP1']) == set(k for k in comps if k.startswith('LED'))
LED_Y = {}
yy = -560.0
for k in DATA_ORDER:
    LED_Y[k] = yy; yy -= 122
yy -= (192-122)  # 跨组距 192 => 从最后数据灯再减 192
for k in CTRL_ORDER:
    LED_Y[k] = yy; yy -= 122
yy -= (192-122)
LED_Y['LEDP1'] = yy
assert LED_Y['LEDP1'] == -3140.0, LED_Y['LEDP1']
for d, y in LED_Y.items():
    layout[d] = dict(x=3845.5, y=float(y), rot=0, layer=1)

# ---------- 阶段 B: Q/R/RP 按 net 配对 ----------
netmap = collections.defaultdict(list)
for d, c in comps.items():
    for p in c.get('pins', []):
        if p.get('net'):
            netmap[p['net']].append(d)
def other_sides(net, des):
    return [x for x in netmap[net] if x != des]

QR = {}
for led in DATA_ORDER + CTRL_ORDER:
    lednets = set(p['net'] for p in comps[led]['pins'] if p.get('net'))
    # Q: 与 LED 共网且非电源/地
    qcand = set()
    for n in lednets:
        if n.upper() in SKIP:
            continue
        for m in other_sides(n, led):
            if m.startswith('Q'):
                qcand.add(m)
    assert len(qcand) == 1, (led, qcand)
    q = qcand.pop()
    # R+VLED: 与 LED 共网的 R（另一端接 +VLED）
    rvled = set()
    for n in lednets:
        if n.upper() in SKIP:
            continue
        for m in other_sides(n, led):
            if m.startswith('R') and not m.startswith('RP') and '+VLED' in [p['net'] for p in comps[m]['pins']]:
                rvled.add(m)
    assert len(rvled) == 1, (led, rvled)
    rv = rvled.pop()
    # R信号: 与 Q 基极共网的 R
    qnets = set(p['net'] for p in comps[q]['pins'] if p.get('net'))
    rbase = set()
    for n in qnets:
        if n.upper() in SKIP or n in lednets:
            continue
        for m in other_sides(n, q):
            if m.startswith('R') and not m.startswith('RP'):
                rbase.add(m)
    assert len(rbase) == 1, (led, q, rbase)
    rb = rbase.pop()
    QR[led] = (q, rv, rb)

allq = [v[0] for v in QR.values()]
allr = [x for v in QR.values() for x in v[1:]]
assert len(allq) == 20 and len(set(allq)) == 20
assert len(allr) == 40 and len(set(allr)) == 40
assert set(allq) == set(k for k in comps if k.startswith('Q'))
assert set(allr) == set(k for k in comps if k.startswith('R') and not k.startswith('RP'))

for led, (q, rv, rb) in QR.items():
    y = LED_Y[led]
    layout[q] = dict(x=3535.0, y=y, rot=90, layer=2)
    layout[rv] = dict(x=3603.0, y=y, rot=90, layer=2)   # R+VLED
    layout[rb] = dict(x=3467.0, y=y, rot=90, layer=2)   # R信号
layout['RP1'] = dict(x=3535.0, y=LED_Y['LEDP1'], rot=90, layer=2)

# ---------- 写盘 ----------
json.dump(layout, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('wrote', OUT, 'entries=', len(layout))
print('U列:', [(COL_X[i], COLUMNS[i]) for i in range(7)])
print('U-U 列内焊盘净距最小 = %.2f mil (%s<->%s)' % (min(g for _,_,g in gap_report), *min(gap_report,key=lambda t:t[2])[:2]))
print('LED分组: data=%d ctrl=%d power=1' % (len(DATA_ORDER), len(CTRL_ORDER)))
print('配对表:')
for led in DATA_ORDER + CTRL_ORDER:
    print('  %-18s y=%7.0f  Q=%-8s R+VLED=%-8s R信号=%s' % (led, LED_Y[led], *QR[led]))
