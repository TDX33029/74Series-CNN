#!/usr/bin/env python3
"""离线生成 B08-6_FC1 完整 layout.json（阶段A+B）"""
import json, re
from collections import defaultdict

BOARD = 'tools/B08_batch/data/B08-6_FC1_board.json'
OUT = 'tools/B08_batch/plans/B08-6_FC1/layout.json'
b = json.load(open(BOARD, encoding='utf-8'))
md = {c['des']: c for c in b['comps']}

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

def pad_extent_y(c):
    """rot=90 后焊盘沿 y 的最大外沿(相对中心): 原 pin 最大|dx| + pad 半径"""
    rmax = max(max(p['pad'][1], p['pad'][2])/2 for p in c['pins'])
    return max(abs(p['x']-c['x']) for p in c['pins']) + rmax

# ---------- 阶段A: U 6列 x3 ----------
COLS = [
    (375.0,    ['U16021', 'U16020', 'U9134']),
    (770.0,    ['U9002',  'U9003',  'U9019']),
    (1184.3,   ['U9020',  'U9027',  'U9023']),
    (1592.3,   ['U9024',  'U9031',  'U9111']),
    (1989.3,   ['U9115',  'U9116',  'U9112']),
    (2400.0,   ['U9028',  'U9032',  'U9144']),
]
TOP_Y = -450.0
layout = {}
u_rows = []
for x, deslist in COLS:
    y = TOP_Y
    for i, des in enumerate(deslist):
        c = md[des]
        L, W = fpLW(c['fp'])
        if i > 0:
            prev = md[deslist[i-1]]
            Lp, _ = fpLW(prev['fp'])
            # 基础本体间隙12mil；含 PDIP-20(L>=950) 的相邻对取14mil 保证焊盘外沿间隙>=8
            gap = 14.0 if (L >= 950 or Lp >= 950) else 12.0
            y -= (Lp/2 + L/2 + gap)
        layout[des] = {'x': x, 'y': round(y, 2), 'rot': 90, 'layer': 1}
        u_rows.append((x, des, round(y, 2), round(L, 1), round(pad_extent_y(c), 1)))

# ---------- 阶段B: LED 21个 122/192 ----------
LED_X = 3845.5
DATA = ['LED_W_ADDR8','LED_W_ADDR10','LED_W_ADDR11','LED_W_ADDR12','LED_W_ADDR13',
        'LED_FC1_ACC17','LED_FC1_ACC18','LED_NEURON31_LO_N','LED_NEURON_PE_N',
        'LED_INDEX31_HI_N','LED_MEM_STAT_ACK']
CTRL = ['LED_ADD_SEL0','LED_ADD_SEL1','LED_CNT_RESET_N','LED_FC1_REQ_START',
        'LED_FC1_REQ_QSTB','LED_FC1_REQ_DONE','LED_FC1_REQ_BUSY','LED_FC1_BUSY_N',
        'LED_RQ_BUSY1']
seq = []
y = -560.0
for d in DATA:
    seq.append((d, y, '数据')); y -= 122.0
y -= (192.0 - 122.0)  # 跨组: 再减70 (已减122, 总192)
for d in CTRL:
    seq.append((d, y, '控制')); y -= 122.0
y -= (192.0 - 122.0)
seq.append(('LEDP1', y, '电源'))
assert len(seq) == 21
for d, yy, grp in seq:
    layout[d] = {'x': LED_X, 'y': round(yy, 2), 'rot': 0, 'layer': 1}

# ---------- 阶段B: Q/R/RP 网表配对 ----------
qs = [c for c in b['comps'] if c['des'].startswith('Q')]
rs = [c for c in b['comps'] if c['des'].startswith('R') and not c['des'].startswith('RP')]
usedq, usedr = set(), set()
Q_X, R_L, R_R, RP_X = 3535.0, 3455.0, 3615.0, 3535.0
pairs = []
for d, yy, grp in seq:
    if d == 'LEDP1':
        layout['RP1'] = {'x': RP_X, 'y': round(yy,2), 'rot': 90, 'layer': 2}
        pairs.append((d, yy, grp, '-RP1-', '-', '-'))
        continue
    led = md[d]
    lnets = {p['net'] for p in led['pins']}
    qm = [q for q in qs if q['des'] not in usedq and any(p['net'] in lnets for p in q['pins'])]
    assert len(qm) == 1, (d, [q['des'] for q in qm])
    q = qm[0]; usedq.add(q['des'])
    qsig = {p['net'] for p in q['pins']} - lnets
    rsig = [r for r in rs if r['des'] not in usedr and any(p['net'] in qsig and p['n']=='1' for p in r['pins'])]
    rpul = [r for r in rs if r['des'] not in usedr and any(p['net'] in lnets and p['n']=='2' for p in r['pins'])]
    assert len(rsig)==1 and len(rpul)==1, (d, rsig, rpul)
    rsig, rpul = rsig[0], rpul[0]
    usedr |= {rsig['des'], rpul['des']}
    layout[q['des']] = {'x': Q_X, 'y': round(yy,2), 'rot': 90, 'layer': 2}
    layout[rpul['des']] = {'x': R_R, 'y': round(yy,2), 'rot': 90, 'layer': 2}  # +VLED 电阻靠近LED
    layout[rsig['des']] = {'x': R_L, 'y': round(yy,2), 'rot': 90, 'layer': 2}  # 信号电阻靠左
    pairs.append((d, yy, grp, q['des'], rpul['des'], rsig['des']))
assert not (set(q['des'] for q in qs)-usedq), '有Q未用'
assert not (set(r['des'] for r in rs)-usedr), '有R未用'

# ---------- 写出 ----------
import os
os.makedirs(os.path.dirname(OUT), exist_ok=True)
json.dump(layout, open(OUT,'w',encoding='utf-8'), ensure_ascii=False, indent=1)
print('wrote', OUT, 'entries=', len(layout))

print('\n--- U 列分配 ---')
for x, deslist in COLS:
    print(f' x={x}: ' + ' ↓ '.join(f'{d}(y={[r[2] for r in u_rows if r[1]==d][0]})' for d in deslist))
print('\n--- LED 分组 ---')
for d, yy, grp, q, rp, rs in pairs:
    print(f' {yy:8.1f} {grp} {d:24s} Q={q:8s} R+VLED={rp:8s} Rsig={rs}')
print('\n--- 关键几何 ---')
print('U x范围', min(x for x,_,_,_,_ in u_rows), max(x for x,_,_,_,_ in u_rows))
print('U 最大焊盘外沿y(相对中心)', max(r[4] for r in u_rows))
print('LED y范围', seq[-1][1], seq[0][1])
