#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B09-3_FC2 完整阶段A+B布局生成器（纯离线）。
阶段A: 复用 B08-3_FC1 已验证的 8 列几何（同板框/同封装组成），U 全部 rot90/layer1。
阶段B: LED 单列 x=3845.5，21灯分组节距122/跨组192；Q/R/RP 严格按 board.json net 配对。
"""
import json, sys

BOARD = 'tools/B09_batch/data/B09-3_FC2_board.json'
SAMPLE = 'tools/B08_batch/plans/B08-3_FC1/layout.json'
OUT = 'tools/B09_batch/plans/B09-3_FC2/layout.json'

board = json.load(open(BOARD, encoding='utf-8'))
sample = json.load(open(SAMPLE, encoding='utf-8'))
cm = {c['des']: c for c in board['comps']}

# ---- 阶段A：U 设计ator 映射（B08 -> B09），按封装/网表J连接模式一一对应 ----
U_MAP = {
    'U9037': 'U9237', 'U9038': 'U9238', 'U9039': 'U9239', 'U9040': 'U9240',
    'U9041': 'U9241', 'U9042': 'U9242', 'U9043': 'U9243', 'U9044': 'U9244',
    'U9045': 'U9245', 'U9046': 'U9246', 'U9047': 'U9247', 'U9048': 'U9248',
    'U9049': 'U9249', 'U9050': 'U9250',
    'U9063': 'U9263', 'U9064': 'U9264', 'U9065': 'U9265', 'U9066': 'U9266',
    'U9071': 'U9271', 'U9072': 'U9272', 'U9073': 'U9273', 'U9074': 'U9274',
    'U9079': 'U9282', 'U9186': 'U9340',
}
assert len(U_MAP) == 24 and set(U_MAP.values()) == set(d for d in cm if d.startswith('U'))

layout = {}
for sdes, bdes in U_MAP.items():
    v = sample[sdes]
    layout[bdes] = {'x': v['x'], 'y': v['y'], 'rot': 90, 'layer': 1}

# ---- 阶段B：LED 分组与 y ----
DATA_ORDER = [
    'LED_DATA0', 'LED_DATA1', 'LED_DATA2', 'LED_DATA3',
    'LED_DATA4', 'LED_DATA5', 'LED_DATA6', 'LED_DATA7',
    'LED_PSUM12', 'LED_PSUM13', 'LED_PSUM14', 'LED_PSUM15',
    'LED_PSUM_C2', 'LED_PSUM_C3',
]
CONTROL_ORDER = [
    'LED_A_LAT0', 'LED_A_LOAD', 'LED_B_LOAD',
    'LED_CLK', 'LED_MEM_STAT_NWE', 'LED_SHIFT_EN',
]
assert set(DATA_ORDER + CONTROL_ORDER + ['LEDP1']) == set(d for d in cm if d.startswith('LED'))

LED_X = 3845.5
Q_X = 3535.0
R_VLED_X = 3603.0
R_SIG_X = 3467.0

def nets(des):
    return [p.get('net') for p in cm[des]['pins'] if p.get('net')]

# 按 net 建立 LED -> (Q, R_VLED, R_SIG) 映射
q_list = [d for d in cm if d.startswith('Q')]
r_list = [d for d in cm if d.startswith('R') and not d.startswith('RP')]
used_q, used_r = set(), set()
led_pair = {}
for led in DATA_ORDER + CONTROL_ORDER:
    nA, nB = nets(led)[0], nets(led)[1]   # nA->Q集电极, nB->+VLED电阻
    qs = [q for q in q_list if q not in used_q and nA in nets(q)]
    assert len(qs) == 1, (led, 'Q', qs)
    q = qs[0]; used_q.add(q)
    qbase = nets(q)[0]
    rv = [r for r in r_list if r not in used_r and '+VLED' in nets(r) and nB in nets(r)]
    rs = [r for r in r_list if r not in used_r and qbase in nets(r)]
    assert len(rv) == 1 and len(rs) == 1, (led, 'R', rv, rs)
    led_pair[led] = (q, rv[0], rs[0])
    used_r.add(rv[0]); used_r.add(rs[0])
assert len(used_q) == 20 and len(used_r) == 40

# y 排布：数据14(节距122) -> 跨组192 -> 控制6(节距122) -> 跨组192 -> LEDP1
y = -560.0
group_of = {}
for led in DATA_ORDER:
    layout[led] = {'x': LED_X, 'y': y, 'rot': 0, 'layer': 1}
    group_of[led] = '数据'
    q, rv, rs = led_pair[led]
    layout[q] = {'x': Q_X, 'y': y, 'rot': 90, 'layer': 2}
    layout[rs] = {'x': R_SIG_X, 'y': y, 'rot': 90, 'layer': 2}
    layout[rv] = {'x': R_VLED_X, 'y': y, 'rot': 90, 'layer': 2}
    y -= 122.0
y -= 70.0   # 192-122 跨组
for led in CONTROL_ORDER:
    layout[led] = {'x': LED_X, 'y': y, 'rot': 0, 'layer': 1}
    group_of[led] = '控制'
    q, rv, rs = led_pair[led]
    layout[q] = {'x': Q_X, 'y': y, 'rot': 90, 'layer': 2}
    layout[rs] = {'x': R_SIG_X, 'y': y, 'rot': 90, 'layer': 2}
    layout[rv] = {'x': R_VLED_X, 'y': y, 'rot': 90, 'layer': 2}
    y -= 122.0
y -= 70.0   # 跨组
layout['LEDP1'] = {'x': LED_X, 'y': y, 'rot': 0, 'layer': 1}
layout['RP1'] = {'x': Q_X, 'y': y, 'rot': 90, 'layer': 2}
assert abs(y + 3140.0) < 0.01, y

# 完整性：24U + 21LED + 20Q + 40R + 1RP = 106；板框/J 不列入
assert len(layout) == 106, len(layout)
assert not any(d.startswith('J') for d in layout)

json.dump(layout, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('wrote', OUT, 'entries=', len(layout))

# 输出配对表供报告使用
print('\nLED配对表:')
for led in DATA_ORDER + CONTROL_ORDER:
    q, rv, rs = led_pair[led]
    print('%-18s y=%7.0f %-5s Q=%-6s R_VLED=%-6s R_SIG=%-6s' %
          (led, layout[led]['y'], group_of[led], q, rv, rs))
print('LEDP1 y=%.0f RP1'%layout['LEDP1']['y'])
