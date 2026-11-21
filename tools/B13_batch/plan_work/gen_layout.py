#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B13_LUT_REF 完整阶段A+B布局生成器（纯离线，不碰 EDA）。
用法: python -I gen_layout.py <board.json> <out_layout.json>
"""
import json, sys, re, collections

board = json.load(open(sys.argv[1], encoding='utf-8'))
outf = sys.argv[2]

def pn(c, n):
    return next((p['net'] for p in c['pins'] if p['n'] == n), None)

comps = board['comps']
leds = [c for c in comps if c['des'].startswith('LED') and not re.match(r'^LEDP\d', c['des'])]
qs   = [c for c in comps if re.match(r'^Q\d+$', c['des'])]
rs   = [c for c in comps if re.match(r'^R\d+$', c['des'])]
rps  = [c for c in comps if re.match(r'^RP\d+$', c['des'])]
assert len(leds) == 24 and len(qs) == 24 and len(rs) == 48 and len(rps) == 1, \
    (len(leds), len(qs), len(rs), len(rps))

# ---- net 严格配对: LED pin1 -> Q pin3 ; Q pin1 -> Rbase pin1 ; LED pin2 -> Rvled pin2(+VLED) ----
pair = {}
for led in leds:
    n1, n2 = pn(led, '1'), pn(led, '2')
    q = next(q for q in qs if pn(q, '3') == n1)
    base = pn(q, '1')
    rb = next(r for r in rs if pn(r, '1') == base)
    rv = next(r for r in rs if pn(r, '2') == n2 and pn(r, '1') == '+VLED')
    pair[led['des']] = {'q': q['des'], 'rb': rb['des'], 'rv': rv['des'], 'sig': pn(rb, '2')}
used = [d for v in pair.values() for d in (v['q'], v['rb'], v['rv'])]
assert len(used) == 72 and len(set(used)) == 72, 'Q/R 配对不唯一'

# ---- 阶段A: 6片 U 分 3 列, 全部 rot90 layer1 ----
# 列C1(DIP-28 ROM对) / C2(A,B地址锁存) / C3(PROD锁存); x间距保证同层焊盘净距>60mil
U_POS = {
    'U11001': (400.0,  -820.0),   # DIP-28 ROM L (LUT_A / ROM_L)
    'U11002': (400.0, -2350.0),   # DIP-28 ROM H (LUT_A / ROM_H)
    'U11003': (1000.0, -700.0),   # DIP-20 A address latch
    'U11004': (1000.0, -1900.0),  # DIP-20 B address latch
    'U11005': (1600.0, -700.0),   # DIP-20 PROD low latch
    'U11006': (1600.0, -1900.0),  # DIP-20 PROD high latch
}

# ---- 阶段B: LED 单列 x=3845, 节距120; 从上往下 = 数据 -> 控制 -> 电源 ----
LED_X = 3845.5
PITCH = 120.0
Y_TOP = -200.0
LEDP_Y = -3140.0
led_order = (
    ['LED_A%d' % i for i in range(6)]                # 6  输入A总线(数据/地址)
    + ['LED_LUT_A%d' % i for i in range(16)]         # 16 LUT地址总线(数据/地址)
    + ['LED_LUT_AB_LATCH', 'LED_LUT_PROD_LATCH']     # 2  锁存控制线
)
assert len(led_order) == 24
assert set(led_order) == set(pair.keys()), (set(led_order) ^ set(pair.keys()))
led_y = {name: Y_TOP - PITCH * i for i, name in enumerate(led_order)}
led_y['LEDP1'] = LEDP_Y

layout = {}
for des, (x, y) in U_POS.items():
    layout[des] = {'x': x, 'y': y, 'rot': 90, 'layer': 1}
for name in led_order + ['LEDP1']:
    layout[name] = {'x': LED_X, 'y': led_y[name], 'rot': 0, 'layer': 1}
for name, y in led_y.items():
    if name == 'LEDP1':
        continue
    p = pair[name]
    layout[p['q']]  = {'x': 3535.0, 'y': y, 'rot': 90, 'layer': 2}
    layout[p['rb']] = {'x': 3467.0, 'y': y, 'rot': 90, 'layer': 2}
    layout[p['rv']] = {'x': 3603.0, 'y': y, 'rot': 90, 'layer': 2}
for rp in rps:
    layout[rp['des']] = {'x': 3535.0, 'y': LEDP_Y, 'rot': 90, 'layer': 2}

assert len(layout) == 6 + 25 + 24 + 48 + 1, len(layout)
json.dump(layout, open(outf, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print('wrote', outf, 'entries', len(layout))
print('LED order / pairing (top->bottom):')
for i, name in enumerate(led_order + ['LEDP1']):
    p = pair.get(name)
    print('  %2d %-22s y=%7.1f  Q=%-5s Rb=%-5s Rv=%-5s sig=%s' %
          (i, name, led_y[name], p['q'] if p else '-', p['rb'] if p else '-',
           p['rv'] if p else '-', p['sig'] if p else 'PWR'))
