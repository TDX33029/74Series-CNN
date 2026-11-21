#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06-1_CONV2 完整阶段 A+B 离线布局生成器（纯离线，不碰 EDA）。

依据 tools/layout_tools/FULL_AB_SPEC.md + CLEARANCE_FIX_GUIDE.md + 样板 B08-3_FC1。
U：8 列全 rot90，列位置按焊盘半宽错列避免跨列同层间隙冲突（目标 >=10mil）。
LED：21 灯单列 x=3845.5，数据14 -> 控制6 -> 电源1，节距 122/跨组 192。
Q/R/RP：严格按 board.json 网表配对，背面 layer2，Q@3535 R@3467/3603 RP@3535。
"""
import json, math, re, sys
from collections import defaultdict

BOARD = r"D:\Document\tempPrj\74Series-CNN\tools\B06_batch\data\B06-1_CONV2_board.json"
OUT = r"D:\Document\tempPrj\74Series-CNN\tools\B06_batch\plans\B06-1_CONV2\layout.json"

b = json.load(open(BOARD, encoding='utf-8'))
cm = {c['des']: c for c in b['comps']}


def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1)) * 1000 / 25.4, float(m.group(2)) * 1000 / 25.4) if m else (None, None)


def rotate(dx, dy, deg):
    t = math.radians(deg)
    return (dx * math.cos(t) + dy * math.sin(t), -dx * math.sin(t) + dy * math.cos(t))


def pad_extent(des, target_rot=90):
    """返回该器件 rot 变更后焊盘相对中心的 (dx,dy,r,net) 列表。"""
    c = cm[des]
    delta = target_rot - float(c.get('rot', 0))
    res = []
    for p in c['pins']:
        ox, oy = p['x'] - c['x'], p['y'] - c['y']
        if abs(delta) > 0.01:
            rx, ry = rotate(ox, oy, -delta)
        else:
            rx, ry = ox, oy
        pa = p.get('pad') or [None, 50, 50]
        r = max(pa[1], pa[2]) / 2 if len(pa) >= 3 else 31.5
        res.append((rx, ry, r, p.get('net') or ''))
    return res


def ideal_y(des):
    j = cm['J20501']
    jnet2y = defaultdict(list)
    for p in j['pins']:
        if p.get('net'):
            jnet2y[p['net']].append(p['y'])
    nets = set(p.get('net') for p in cm[des]['pins'] if p.get('net'))
    jn = [n for n in nets if n in jnet2y]
    if not jn:
        return -3019.9  # 与样板一致：无排针网络芯片排底部
    return sum(sum(jnet2y[n]) / len(jnet2y[n]) for n in jn) / len(jn)


def jcount(des):
    j = cm['J20501']
    jnets = set(p.get('net') for p in j['pins'] if p.get('net'))
    return len(set(p.get('net') for p in cm[des]['pins']) & jnets)


# ---------------- 阶段 B：LED / Q / R / RP ----------------
LED_DATA = ['LED_S12_13', 'LED_S12_12', 'LED_S12_11', 'LED_S12_10',
            'LED_PSUM_C3', 'LED_PSUM_C2', 'LED_PSUM_C1',
            'LED_PSUM16', 'LED_PSUM15', 'LED_PSUM14', 'LED_PSUM13',
            'LED_PSUM12', 'LED_PSUM11', 'LED_PSUM10']
LED_CTRL = ['LED_SHIFT_EN', 'LED_RESET_N', 'LED_POINT_LAST_C',
            'LED_POINT_LAST', 'LED_CLK', 'LED_ACC22']
assert len(LED_DATA) + len(LED_CTRL) + 1 == 21

led_y = []
y = -560.0
for d in LED_DATA:
    led_y.append((d, y)); y -= 122.0
y -= 192 - 122  # 上一行已减 122，再减 70 使总跨组=192
for d in LED_CTRL:
    led_y.append((d, y)); y -= 122.0
y -= 192 - 122
led_y.append(('LEDP1', y))
assert len(led_y) == 21 and abs(led_y[-1][1] - (-3140.0)) < 0.01, led_y[-1]

# 网表配对：LED.pin1 -> Q.pin3；LED.pin2 -> R_vled.pin2(+VLED@pin1)；Q.pin1 -> R_sig.pin1
def pin_net(des, n):
    for p in cm[des]['pins']:
        if p['n'] == str(n):
            return p.get('net') or ''
    return ''

qs = [c['des'] for c in b['comps'] if c['des'].startswith('Q')]
rs = [c['des'] for c in b['comps'] if c['des'].startswith('R') and not c['des'].startswith('RP')]
q_by_pin3 = defaultdict(list)
for q in qs:
    q_by_pin3[pin_net(q, 3)].append(q)
r_by_pin2 = defaultdict(list)
for r in rs:
    r_by_pin2[pin_net(r, 2)].append(r)
r_by_pin1 = defaultdict(list)
for r in rs:
    r_by_pin1[pin_net(r, 1)].append(r)

pairing = []
used_q, used_r = set(), set()
for led, ly in led_y:
    if led == 'LEDP1':
        continue
    n1, n2 = pin_net(led, 1), pin_net(led, 2)
    qcand = [q for q in q_by_pin3[n1] if q not in used_q]
    assert len(qcand) == 1, (led, 'Q', qcand)
    q = qcand[0]; used_q.add(q)
    vcand = [r for r in r_by_pin2[n2] if r not in used_r and pin_net(r, 1) == '+VLED']
    assert len(vcand) == 1, (led, 'Rvled', vcand)
    rv = vcand[0]; used_r.add(rv)
    scand = [r for r in r_by_pin1[pin_net(q, 1)] if r not in used_r]
    assert len(scand) == 1, (led, 'Rsig', scand)
    rs_ = scand[0]; used_r.add(rs_)
    pairing.append((led, ly, q, rv, rs_))
assert len(used_q) == 20 and len(used_r) == 40

# ---------------- 阶段 A：U 分 8 列 ----------------
# 列 x 依焊盘半宽错列（非等距），保证相邻列跨列不同网络焊盘水平净距 >=10mil。
COL_X = [380.0, 768.0, 1166.0, 1564.0, 2112.0, 2644.0, 3184.0, 3560.0]
COL_CHIPS = [
    ['U8090', 'U8095', 'U8096', 'U8097'],                 # C1 DIP16x4 (高排针连接)
    ['U8068', 'U8069', 'U8070', 'U8071'],                 # C2 DIP16x4 (7 J nets)
    ['U8066', 'U8067', 'U8144'],                          # C3 PDIP20x2 + PDIP14(远离背面R带)
    ['U8072', 'U8073', 'U8092'],                          # C4 PDIP20x2 + DIP16
    ['U8082', 'U8083'],                                   # C5 PDIP28x2
    ['U8084', 'U8085'],                                   # C6 PDIP28x2
    ['U8074', 'U8075', 'U8076', 'U8077'],                 # C7 DIP16x4
    ['U8091', 'U8093', 'U8098', 'U8187'],                 # C8 DIP16x3 + DIP14x1
]
all_u = [c['des'] for c in b['comps'] if c['des'].startswith('U')]
flat = [d for col in COL_CHIPS for d in col]
assert sorted(flat) == sorted(all_u), (set(all_u) - set(flat), set(flat) - set(all_u))

layout = {}
for ci, chips in enumerate(COL_CHIPS):
    # 列内按“排针理想 y”从上到下排序（理想 y 大者在上）
    chips = sorted(chips, key=lambda d: -ideal_y(d))
    Ls = [fpLW(cm[d]['fp'])[0] for d in chips]
    gap = 8.0 if len(chips) >= 4 else 10.0
    span = sum(Ls) + (len(chips) - 1) * gap
    # 顶芯片中心：使最上焊盘距板上沿 >= 11.8mil（留 15mil 余量）
    ext = max(math.hypot(dx, dy) * 0 + abs(dy) + r for dx, dy, r, n in pad_extent(chips[0]))
    top_center = -(ext + 15.0)
    # 若底部越界则整体上移
    def centers(tc):
        out = [tc]
        for i in range(1, len(chips)):
            out.append(out[-1] - (Ls[i-1] / 2 + gap + Ls[i] / 2))
        return out
    cs = centers(top_center)
    while True:
        last = chips[-1]
        bot_ext = max(abs(dy) + r for dx, dy, r, n in pad_extent(last))
        if cs[-1] - bot_ext >= -3228.3465 + 11.8 + 2:
            break
        top_center += 10.0
        cs = centers(top_center)
    for d, cy in zip(chips, cs):
        layout[d] = {'x': COL_X[ci], 'y': round(cy, 2), 'rot': 90, 'layer': 1}

# LED
for d, ly in led_y:
    layout[d] = {'x': 3845.5, 'y': ly, 'rot': 0, 'layer': 1}
# Q / R
for led, ly, q, rv, rs_ in pairing:
    layout[q] = {'x': 3535.0, 'y': ly, 'rot': 90, 'layer': 2}
    layout[rv] = {'x': 3603.0, 'y': ly, 'rot': 90, 'layer': 2}
    layout[rs_] = {'x': 3467.0, 'y': ly, 'rot': 90, 'layer': 2}
# RP
layout['RP1'] = {'x': 3535.0, 'y': -3140.0, 'rot': 90, 'layer': 2}

assert len(layout) == 26 + 21 + 20 + 40 + 1, len(layout)
json.dump(layout, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('wrote', OUT, 'entries=', len(layout))

# ---------------- 自检：列内本体间隙 / 跨列焊盘净距 ----------------
print('\n[列内本体间隙]')
for ci, chips in enumerate(COL_CHIPS):
    seq = sorted([d for d in chips], key=lambda d: -layout[d]['y'])
    gg = []
    for a, bdes in zip(seq, seq[1:]):
        la = fpLW(cm[a]['fp'])[0]; lb = fpLW(cm[bdes]['fp'])[0]
        gg.append(round((layout[a]['y'] - layout[bdes]['y']) - (la + lb) / 2, 2))
    print(f'  C{ci+1} x={COL_X[ci]:>7} n={len(seq)} gap={gg} y=[{layout[seq[0]]["y"]},{layout[seq[-1]]["y"]}]')

print('\n[跨列焊盘水平最小净距(同层不同net)]')
for i in range(8):
    if i >= 7: break
    A = [p for d in COL_CHIPS[i] for p in pad_extent(d)]
    B = [p for d in COL_CHIPS[i+1] for p in pad_extent(d)]
    best = (1e9, None)
    for ax, ay, ar, an in A:
        for bx, by, br, bn in B:
            if an and bn and an == bn: continue
            px, py = layout[COL_CHIPS[i][0]]['x'] + ax, layout[COL_CHIPS[i+1][0]]['x'] + bx
            g = abs(px - py) - ar - br
            if g < best[0]: best = (g, (round(px, 1), round(py, 1)))
    print(f'  C{i+1}->C{i+2}: {best[0]:.2f} mil  (dx_pair={best[1]})')
