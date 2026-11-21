#!/usr/bin/env python3
"""B06-7_CONV2 完整阶段A+B 离线布局生成器（纯离线，不碰EDA）。
用法: python -I gen_layout_b067.py <board.json> <out_layout.json>
"""
import json, sys, re
from collections import defaultdict

board_path, out_path = sys.argv[1], sys.argv[2]
b = json.load(open(board_path, encoding='utf-8'))
comps = {c['des']: c for c in b['comps']}
def N(d): return [p.get('net') for p in comps[d]['pins']]
def halflen(d):
    m = re.search(r'L([\d.]+)-W', comps[d]['fp'])
    return float(m.group(1)) * 1000 / 25.4 / 2.0

layout = {}

# ---------- 阶段B: LED 分组排序 ----------
DATA = ['LED_DATA4','LED_DATA5','LED_ACC23',
        'LED_IN_ADDR0','LED_IN_ADDR1','LED_IN_ADDR2','LED_IN_ADDR3',
        'LED_W_ADDR0','LED_W_ADDR1','LED_W_ADDR2','LED_W_ADDR3',
        'LED_OUT_ADDR0','LED_OUT_ADDR1','LED_OUT_ADDR2']
CTRL = ['LED_SY12_C0','LED_INA_C0','LED_KX_LAST_LO_N','LED_BUSY_N',
        'LED_ADD_SEL0','LED_ADD_SEL1']
PWR  = ['LEDP1']
order = DATA + CTRL + PWR
grp = {}
for d in DATA: grp[d] = 'D'
for d in CTRL: grp[d] = 'C'
for d in PWR:  grp[d] = 'P'

LED_X = 3845.5
y = -560.0
led_y = {}
for i, d in enumerate(order):
    led_y[d] = y
    layout[d] = {'x': LED_X, 'y': y, 'rot': 0, 'layer': 1}
    if i < len(order) - 1:
        y -= 122.0 if grp[order[i+1]] == grp[d] else 192.0

# ---------- 阶段B: Q/R/RP 按 net 配对 ----------
qs = [c['des'] for c in b['comps'] if c['des'].startswith('Q')]
rs = [c['des'] for c in b['comps'] if c['des'].startswith('R') and not c['des'].startswith('RP')]
q_by_c3 = {N(q)[2]: q for q in qs}
r_by_pin1 = {N(r)[0]: r for r in rs}
r_by_pin2 = defaultdict(list)
for r in rs: r_by_pin2[N(r)[1]].append(r)

Q_X, R_HI, R_LO, RP_X = 3535.0, 3603.0, 3467.0, 3535.0
used_q, used_r = [], []
for d in order:
    yy = led_y[d]
    if grp[d] == 'P':
        layout['RP1'] = {'x': RP_X, 'y': yy, 'rot': 90, 'layer': 2}
        continue
    n = N(d)
    q = q_by_c3[n[0]]
    rv = r_by_pin1[n[1]]
    rsig = r_by_pin2[N(q)[0]][0]
    layout[q]  = {'x': Q_X,  'y': yy, 'rot': 90, 'layer': 2}
    layout[rv] = {'x': R_HI, 'y': yy, 'rot': 90, 'layer': 2}
    layout[rsig]= {'x': R_LO, 'y': yy, 'rot': 90, 'layer': 2}
    used_q.append(q); used_r += [rv, rsig]
assert len(set(used_q)) == 20 and len(set(used_r)) == 40, 'Q/R配对不全'

# ---------- 阶段A: U 分5列 ----------
# 列 x 间距 450mil -> 跨列焊盘水平净距 >=~74mil(>>10mil)
COLS = [
    (380.0,  ['U8146','U8147']),                 # C1 地址锁存(排针14pin)
    (830.0,  ['U8128','U8124','U8131']),         # C2 MX2/MX1
    (1280.0, ['U8040','U8030','U8035']),         # C3 W/IN地址、KY
    (1730.0, ['U8036','U8012','U8027']),         # C4 KYK/KX/T1
    (2180.0, ['U8023','U8127']),                 # C5 SY12/MX1
]
BODY_GAP = 10.0
CENTER_Y = -1614.17   # 板中心
for cx, us in COLS:
    halfs = [halflen(u) for u in us]
    total = sum(2*h for h in halfs) + BODY_GAP*(len(us)-1)
    top = CENTER_Y + total/2.0
    for u, h in zip(us, halfs):
        uy = top - h
        layout[u] = {'x': cx, 'y': round(uy,2), 'rot': 90, 'layer': 1}
        top = uy - h - BODY_GAP

# ---------- 断言:授权对象齐全,固定对象未列入 ----------
auth = [c['des'] for c in b['comps'] if not (c['des'].startswith('J') and not c['des'].startswith('LED'))]
missing = [d for d in auth if d not in layout]
assert not missing, f'缺器件: {missing}'
assert not any(d.startswith('J') for d in layout if not d.startswith('LED')), 'J被列入layout'
json.dump(layout, open(out_path,'w',encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'wrote {out_path}: entries={len(layout)} '
      f'(U{sum(1 for d in layout if d.startswith("U"))} '
      f'LED{sum(1 for d in layout if d.startswith("LED"))} '
      f'Q{sum(1 for d in layout if d.startswith("Q"))} '
      f'R{sum(1 for d in layout if d.startswith("R") and not d.startswith("RP"))} '
      f'RP{sum(1 for d in layout if d.startswith("RP"))})')
print('LED y:', {d: round(led_y[d],1) for d in order})
