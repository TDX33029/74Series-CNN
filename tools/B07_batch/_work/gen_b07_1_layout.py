#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B07-1_POOL2 完整阶段A+B 布局生成器（纯离线，不碰EDA）。

阶段A: 31片U 复用同类样板 B05-1 的8列方案（U50xx -> U51xx，+100 映射，
       封装/网络拓扑逐一核对完全一致），rot=90 layer=1。
阶段B: 32 LED 单列 x=3845 节距95 跨组165；从上到下 数据23 -> 控制8 -> 电源1(LEDP1)。
       每个非电源LED同y配 1Q(x=3624/3572交替, rot=0) + 2R(x=3704 +VLED / x=3492 信号, rot=90)；
       LEDP1同y配 RP1(x=3572, rot=90)。Q/R/RP 全部 layer=2（与 B05-1 样板 rot 一致）。
       整列下移12mil 消除顶行 Q 越界（样板 B05-1 的 Q20002 既存越界项）。
       Q/R 与 LED 的配对严格按网表 net 连通关系计算。
用法: python -I gen_b07_1_layout.py <board.json> <B05_layout.json> <out_layout.json>
"""
import json, sys

board = json.load(open(sys.argv[1], encoding='utf-8'))
b05plan = json.load(open(sys.argv[2], encoding='utf-8'))
outf = sys.argv[3]

comps = board['comps']
byname = {c['des']: c for c in comps}

# ---------- 阶段A: U 分列（复用 B05-1 已验证坐标） ----------
layout = {}
u_map = []
for des5, v in b05plan.items():
    if not des5.startswith('U'):
        continue
    des7 = 'U' + str(int(des5[1:]) + 100)
    assert des7 in byname, f'{des7} 不在 B07-1 板数据'
    assert byname[des7]['fp'] == byname[des5]['fp'] if des5 in byname else True
    layout[des7] = {'x': v['x'], 'y': v['y'], 'rot': 90, 'layer': 1}
    u_map.append((des7, des5, v['x'], v['y']))

# ---------- LED 顺序（B05-1 样板从上到下，POOL1->POOL2 / P1->P2） ----------
led_order = [
    # 数据指示组（顶部，23）
    'LED_POOL2_OUT_DATA7','LED_POOL2_OUT_DATA6','LED_POOL2_OUT_DATA4',
    'LED_POOL2_OUT_DATA2','LED_POOL2_OUT_DATA1',
    'LED_POOL2_OUT_ADDR5','LED_POOL2_OUT_ADDR4','LED_POOL2_OUT_ADDR3',
    'LED_POOL2_OUT_ADDR2','LED_POOL2_OUT_ADDR10','LED_POOL2_OUT_ADDR1',
    'LED_POOL2_IN_ADDR9','LED_POOL2_IN_ADDR8','LED_POOL2_IN_ADDR7',
    'LED_POOL2_IN_ADDR6','LED_POOL2_IN_ADDR5','LED_POOL2_IN_ADDR3',
    'LED_POOL2_IN_ADDR2','LED_POOL2_IN_ADDR11','LED_POOL2_IN_ADDR1',
    'LED_POOL2_IN_ADDR0','LED_DATA4','LED_ADC1',
    # 控制线组（中部，8）
    'LED_POOL2_MEM_NCE_OUT','LED_POOL2_MEM_NCE_IN','LED_POOL2_BUSY_N',
    'LED_POOL2_BUSY','LED_P2_START','LED_MEM_DONE','LED_MEM_ACK','LED_C1',
    # 电源指示（最下，1）
    'LEDP1',
]
assert len(led_order) == 32 and len(set(led_order)) == 32
assert set(led_order) == set(c['des'] for c in comps if c['des'].startswith('LED')), 'LED名称集合不匹配'

# y 坐标：数据组 -65 起、节距95；跨组165；控制组 -2320 起节距95；LEDP1 -3150
# 整体上移/下移 12mil（Y_SHIFT=-12）：样板 B05-1 顶行 Q 焊盘中心 y=-27.6、外沿 -7.9，
# 越过板框上沿 11.8mil 禁布线（原板既存越界）。本板 Q 为可移动对象，统一把 LED/Q/R/RP
# 整列下移 12mil 消除越界，节距/跨组距/同 y 配对关系完全不变。
Y_SHIFT = -12.0
led_y = {}
for i, des in enumerate(led_order[:23]):
    led_y[des] = -65.0 - 95.0 * i + Y_SHIFT
for i, des in enumerate(led_order[23:31]):
    led_y[des] = -2320.0 - 95.0 * i + Y_SHIFT
led_y['LEDP1'] = -3150.0 + Y_SHIFT
for des in led_order:
    layout[des] = {'x': 3845.0, 'y': led_y[des], 'rot': 0, 'layer': 1}

# ---------- 网表驱动的 LED<->Q/R 配对 ----------
leds = [c for c in comps if c['des'].startswith('LED') and c['des'] != 'LEDP1']
qs = [c for c in comps if c['des'].startswith('Q')]
rs = [c for c in comps if c['des'].startswith('R') and not c['des'].startswith('RP')]
rps = [c for c in comps if c['des'].startswith('RP')]
POWER = {'GND', '+VLED', '+5V'}
idx = {}
for typ, arr in [('Q', qs), ('R', rs)]:
    for c in arr:
        for p in c['pins']:
            n = p['net']
            if n and n not in POWER and not n.startswith('UNCONNECTED'):
                idx.setdefault(n, []).append((typ, c['des']))
rs_byname = {c['des']: c for c in rs}

pair_rows = []
used_q, used_r = set(), set()
for pos, led in enumerate(led_order[:31]):   # 按最终排布顺序配对；电源灯LEDP1单独
    lc = byname[led]
    nets = [p['net'] for p in lc['pins']]
    qc = []
    for n in nets:
        qc += [x for x in idx.get(n, []) if x[0] == 'Q']
    qdes = sorted(set(x[1] for x in qc))[0]
    q = byname[qdes]
    qnets = set(p['net'] for p in q['pins'])
    other = [n for n in nets if n not in qnets]     # 接 +VLED 的 LED 网
    qsig = [n for n in qnets if n not in POWER and n not in nets]
    rv = [x[1] for x in idx.get(other[0], []) if x[0] == 'R'] if other else []
    rv = [d for d in rv if '+VLED' in [p['net'] for p in rs_byname[d]['pins']]]
    rsg = [x[1] for x in idx.get(qsig[0], []) if x[0] == 'R'] if qsig else []
    rsg = [d for d in rsg if '+VLED' not in [p['net'] for p in rs_byname[d]['pins']]]
    assert rv and rsg, f'{led} 配对R缺失 {rv} {rsg}'
    used_q.add(qdes); used_r.add(rv[0]); used_r.add(rsg[0])
    # Q 两列按排布顺序交替（偶数位 x=3624，奇数位 x=3572）
    qx = 3624.0 if pos % 2 == 0 else 3572.0
    y = led_y[led]
    layout[qdes] = {'x': qx, 'y': y, 'rot': 0, 'layer': 2}
    layout[rv[0]] = {'x': 3704.0, 'y': y, 'rot': 90, 'layer': 2}   # +VLED 电阻（样板 rot=90 竖放）
    layout[rsg[0]] = {'x': 3492.0, 'y': y, 'rot': 90, 'layer': 2}   # 信号电阻（样板 rot=90 竖放）
    pair_rows.append((led, y, qdes, qx, rv[0], rsg[0]))

assert used_q == set(c['des'] for c in qs), 'Q 未全部使用'
assert used_r == set(c['des'] for c in rs), 'R 未全部使用'
assert len(rps) == 1
layout[rps[0]['des']] = {'x': 3572.0, 'y': led_y['LEDP1'], 'rot': 90, 'layer': 2}

# ---------- 写出 ----------
json.dump(layout, open(outf, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'wrote {outf}: entries={len(layout)} (U={len(u_map)}, LED=32, Q={len(qs)}, R={len(rs)}, RP={len(rps)})')
print('\n[U列分配]  des7 <- des5 @ (x,y)')
for des7, des5, x, y in sorted(u_map, key=lambda t: (t[2], -t[3])):
    print(f'  {des7} <- {des5} @({x:.1f},{y:.2f})')
print('\n[LED分组顺序 上->下]  y | Q(x) | Rvled | Rsig')
for led, y, qdes, qx, rv, rsg in pair_rows:
    print(f'  {led:28s} y={y:8.1f} | {qdes}@{qx:.0f} | {rv} | {rsg}')
print(f'  LEDP1 y={led_y["LEDP1"]:.1f} | RP1@3572')
