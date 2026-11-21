#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B12-3_HOSTIO 完整阶段A+B 离线布局生成器（纯离线，不碰 EDA）。
依据 netlist 连通关系自动配对 LED/Q/R/RP，输出 layout.json。
"""
import json, re, collections

BOARD = 'tools/B12_batch/data/B12-3_HOSTIO_board.json'
OUT = 'tools/B12_batch/plans/B12-3_HOSTIO/layout.json'

b = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in b['comps']}

def nets(des):
    return set(str(p.get('net', '')) for p in comps[des]['pins'])

# ---------- 1. 按 net 建立 LED -> (Q, VLED R, signal R) 核心配对 ----------
leds = [d for d in comps if d.startswith('LED') and not d.startswith('LEDP')]
pwr_leds = [d for d in comps if d.startswith('LEDP')]
qs = [d for d in comps if d.startswith('Q')]
rs = [d for d in comps if d.startswith('R') and not d.startswith('RP')]

core = {}   # led -> {'Q':..,'vled':..,'sig':..}
used_q, used_r = set(), set()
for led in leds:
    ln = nets(led)                       # LED 两端 $4N net
    # Q: pin3(集电极) net 命中 LED 某一端
    q = next(q for q in qs if q not in used_q and len(nets(q) & ln) == 1)
    qn = nets(q)
    qbase = next(n for n in qn if n.startswith('$4N') and n not in ln)  # pin1 基极
    # VLED 电阻：含 LED 另一端 net 且含 +VLED
    vled = next(r for r in rs if r not in used_r and '+VLED' in nets(r) and (nets(r) & ln))
    # 信号电阻：含 Q 基极 net
    sig = next(r for r in rs if r not in used_r and qbase in nets(r))
    core[led] = {'Q': q, 'vled': vled, 'sig': sig, 'qbase': qbase}
    used_q.add(q); used_r |= {vled, sig}

extra_r = [r for r in rs if r not in used_r]   # 多出的 16 个 R
assert len(extra_r) == 16, f'extra R count = {len(extra_r)}'
assert set(extra_r) == {f'R{n}' for n in range(9001, 9017)}, extra_r

# ---------- 2. 16 个额外 R 按连通关系挂到同 y 的 LED ----------
# R9001..R9008 = H_A0..H_A7 下拉，经 U10004 缓冲对应 ADDR0..ADDR7 -> LED_ADDR0..7
# R9009(H_A8)/R9010(H_A9) = 无对应 ADDR8/9 LED，归入 H_A 指示灯组(LED_H_A10/H_A11)
# R9011..R9015 = H_A10..H_A14 下拉，与 LED_H_A10..H_A14 直接同 net(经信号电阻R8..R12)
# R9016 = H_A15 下拉，经 U10005 缓冲对应 ADDR15 -> LED_ADDR15
extra_map = {}
for i in range(8):
    extra_map[f'R{9001+i}'] = f'LED_ADDR{i}'
extra_map['R9009'] = 'LED_H_A10'
extra_map['R9010'] = 'LED_H_A11'
for i in range(5):
    extra_map[f'R{9011+i}'] = f'LED_H_A{i+10}'
extra_map['R9016'] = 'LED_ADDR15'
assert set(extra_map) == set(extra_r)

# 每 LED 的额外 R 列表
extra_of = collections.defaultdict(list)
for r, led in extra_map.items():
    extra_of[led].append(r)

# ---------- 3. LED 从上到下分组与 y 坐标 ----------
def led_num(d):
    m = re.search(r'(\d+)$', d)
    return int(m.group(1)) if m else -1

data_leds = sorted([d for d in leds if d.startswith('LED_ADDR')], key=led_num)   # 14
ctrl_leds = sorted([d for d in leds if d.startswith('LED_H_A')], key=led_num) + ['LED_NOT_LOAD_EN']  # 6
assert len(data_leds) == 14 and len(ctrl_leds) == 6 and len(pwr_leds) == 1

order = []
# 数据组 14，组内节距 122；跨组距 192（按相邻 LED 间距计，不是累加额外 122）
for i, d in enumerate(data_leds):
    order.append((d, -560.0 - i*122))
ctrl_y0 = -560.0 - (len(data_leds)-1)*122 - 192
for i, d in enumerate(ctrl_leds):
    order.append((d, ctrl_y0 - i*122))
pwr_y = ctrl_y0 - (len(ctrl_leds)-1)*122 - 192
order.append((pwr_leds[0], pwr_y))
assert len(order) == 21 and abs(order[-1][1] - (-3140)) < 0.01, order[-1]

LED_X = 3845.5
Q_X = 3535.0
R_SIG_X = 3455.0       # 与 Q 焊盘净距 >10mil（原 3467 会与 Q 焊盘重叠 0.25mil）
R_VLED_X = 3615.0
R_EXTRA_X = [3385.0, 3315.0]   # 额外 R 的左侧槽位
RP_X = 3535.0

layout = {}
# ---------- 4. 阶段A：2 片 U 分 2 列，全 rot90 ----------
# 理想 y（由 J 网络计算）：U10004=-1870, U10005=-1917；取各自理想 y 使排针偏差最小
layout['U10004'] = {'x': 380.0, 'y': -1870.0, 'rot': 90, 'layer': 1}
layout['U10005'] = {'x': 778.0, 'y': -1917.0, 'rot': 90, 'layer': 1}

# ---------- 5. 阶段B：LED + Q/R/RP ----------
for led, ly in order:
    layout[led] = {'x': LED_X, 'y': ly, 'rot': 0, 'layer': 1}
    if led.startswith('LEDP'):
        layout['RP1'] = {'x': RP_X, 'y': ly, 'rot': 90, 'layer': 2}
        continue
    c = core[led]
    layout[c['Q']] = {'x': Q_X, 'y': ly, 'rot': 90, 'layer': 2}
    layout[c['sig']] = {'x': R_SIG_X, 'y': ly, 'rot': 90, 'layer': 2}
    layout[c['vled']] = {'x': R_VLED_X, 'y': ly, 'rot': 90, 'layer': 2}
    for k, r in enumerate(extra_of.get(led, [])):
        layout[r] = {'x': R_EXTRA_X[k], 'y': ly, 'rot': 90, 'layer': 2}

# 完整性检查
assert len(layout) == 100, len(layout)
assert set(layout) == set(d for d in comps if not d.startswith('J')), \
    set(d for d in comps if not d.startswith('J')) ^ set(layout)

json.dump(layout, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1, sort_keys=True)
print(f'wrote {OUT}: {len(layout)} entries '
      f'(U2 + LED21 + Q20 + R56 + RP1)')

# 打印配对表供报告使用
print('\n=== LED y / Q / R 配对 ===')
for led, ly in order:
    c = core.get(led)
    if c:
        print(f'{led:18s} y={ly:8.0f} Q={c["Q"]:5s} sigR={c["sig"]:7s} vledR={c["vled"]:7s} extraR={extra_of.get(led,[])}')
    else:
        print(f'{led:18s} y={ly:8.0f} RP1@{RP_X}')
