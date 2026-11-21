#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06-2_CONV2 完整阶段A+B 布局生成器（纯离线）。

依据 FULL_AB_SPEC.md / CLEARANCE_FIX_GUIDE.md：
- U 分 8 列，全 rot=90 layer=1，本体逐片从 footprint 解析，同层 U-U 焊盘目标 >=10mil
- LED 21 个 单列 x=3845.5，节距122/跨组192，分组 数据->控制->电源
- Q x=3535, R信号 x=3467, R_VLED x=3603，均背面 layer2 rot90，同 y 按网表配对
- RP1 x=3535（远离 LED 列），与 LEDP1 同 y
- 板框 polygon 与排针 J 不列入 layout.json，保持原样
"""
import json, math, re, sys

BOARD = 'tools/B06_batch/data/B06-2_CONV2_board.json'
OUT = 'tools/B06_batch/plans/B06-2_CONV2/layout.json'
EDGE = 11.8

d = json.load(open(BOARD, encoding='utf-8'))
cm = {c['des']: c for c in d['comps']}


def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1)) * 1000 / 25.4, float(m.group(2)) * 1000 / 25.4) if m else (None, None)


def rotate(dx, dy, deg):
    t = math.radians(deg)
    return (dx * math.cos(t) + dy * math.sin(t), -dx * math.sin(t) + dy * math.cos(t))


def u_pad_extent_y(des):
    """rot=0->90 (delta=+90) 后焊盘相对中心的 y 最大外沿（含半径）。"""
    c = cm[des]
    e = 0.0
    for p in c['pins']:
        dx = p['x'] - c['x']
        dy = p['y'] - c['y']
        _, ry = rotate(dx, dy, -90)
        pa = p.get('pad') or []
        r = max(pa[1], pa[2]) / 2 if len(pa) >= 3 else 31.5
        e = max(e, abs(ry) + r)
    return e


# ---------------- 阶段 A：U 8 列 ----------------
COLS = [
    # (x, [芯片 上->下])   PDIP-20 高J网靠左，PDIP-28 强连接对置中，DIP-16 列后置
    (380.0,  ['U8052', 'U8053', 'U8054']),
    (778.0,  ['U8060', 'U8061', 'U8055']),
    (1326.0, ['U8080', 'U8081']),
    (1858.0, ['U8078', 'U8079']),
    (2394.0, ['U8062', 'U8063', 'U8064', 'U8065']),
    (2768.0, ['U8056', 'U8057', 'U8058', 'U8059']),
    (3142.0, ['U8087', 'U8088', 'U8089', 'U8094']),
    (3540.0, ['U8086', 'U8099', 'U8186']),
]

layout = {}
col_report = []
for ci, (x, chips) in enumerate(COLS):
    Ls = [fpLW(cm[ch]['fp'])[0] for ch in chips]
    es = [u_pad_extent_y(ch) for ch in chips]
    n = len(chips)
    g = 8.0 if n >= 4 else 10.0
    ds = [(Ls[i] + Ls[i + 1]) / 2.0 + g for i in range(n - 1)]
    span = sum(ds)
    upper = -EDGE - es[0]                          # y0 上限（顶端焊盘不越上边界）
    lower = -(3228.3465 - EDGE) + span + es[-1]     # y0 下限（底端焊盘不越下边界）
    if lower > upper:
        print(f'!! 列 C{ci+1} x={x} 垂直空间不足: lower={lower:.1f} upper={upper:.1f}', file=sys.stderr)
    y0 = (upper + lower) / 2.0
    ys = [y0]
    for dd in ds:
        ys.append(ys[-1] - dd)
    for ch, y in zip(chips, ys):
        layout[ch] = {'x': x, 'y': round(y, 2), 'rot': 90, 'layer': 1}
    col_report.append((ci + 1, x, chips, [round(y, 2) for y in ys], g))

# ---------------- 阶段 B：LED/Q/R/RP ----------------
# 网表配对（由 board.json 引脚 net 解析，已独立核对 20Q/40R 各用一次）
PAIR = {
    'LED_ACC31':        ('Q21025', 'R31050', 'R31049'),
    'LED_MEM_STAT_DONE':('Q21026', 'R1',      'R31051'),
    'LED_A_LAT0':       ('Q21027', 'R2',      'R31052'),
    'LED_A_LAT1':       ('Q21028', 'R3',      'R31053'),
    'LED_A_LAT2':       ('Q21029', 'R4',      'R31054'),
    'LED_A_LAT3':       ('Q21030', 'R5',      'R31055'),
    'LED_SAT_FLAG':     ('Q21031', 'R31057', 'R31056'),
    'LED_A_LOAD':       ('Q21032', 'R31059', 'R31058'),
    'LED_B_LOAD':       ('Q21033', 'R31061', 'R31060'),
    'LED_SHIFT_EN':     ('Q21034', 'R31063', 'R31062'),
    'LED_PSUM0':        ('Q21035', 'R31065', 'R31064'),
    'LED_PSUM1':        ('Q21036', 'R31067', 'R31066'),
    'LED_PSUM2':        ('Q21037', 'R31069', 'R31068'),
    'LED_PSUM3':        ('Q21038', 'R31071', 'R31070'),
    'LED_CLK':          ('Q21039', 'R31073', 'R31072'),
    'LED_PSUM_C0':      ('Q21040', 'R31075', 'R31074'),
    'LED_ACC_LD':       ('Q21041', 'R31077', 'R31076'),
    'LED_DATA0':        ('Q21042', 'R31079', 'R31078'),
    'LED_DATA5':        ('Q21043', 'R31081', 'R31080'),
    'LED_DATA6':        ('Q21044', 'R31083', 'R31082'),
}
DATA = ['LED_DATA0', 'LED_DATA5', 'LED_DATA6', 'LED_PSUM0', 'LED_PSUM1',
        'LED_PSUM2', 'LED_PSUM3', 'LED_PSUM_C0', 'LED_ACC31']
CTRL = ['LED_A_LAT0', 'LED_A_LAT1', 'LED_A_LAT2', 'LED_A_LAT3', 'LED_A_LOAD',
        'LED_B_LOAD', 'LED_ACC_LD', 'LED_CLK', 'LED_MEM_STAT_DONE',
        'LED_SAT_FLAG', 'LED_SHIFT_EN']
PWR = ['LEDP1']
assert len(DATA) + len(CTRL) + len(PWR) == 21
assert set(DATA) | set(CTRL) | set(PWR) == set(PAIR) | {'LEDP1'}

LED_X = 3845.5
Q_X, RS_X, RV_X = 3535.0, 3467.0, 3603.0
Y_TOP = -560.0
PITCH, CROSS = 122.0, 192.0

y = Y_TOP
led_order = []
for group, names in (('数据', DATA), ('控制', CTRL), ('电源', PWR)):
    for k, led in enumerate(names):
        if k > 0:
            y -= PITCH
        layout[led] = {'x': LED_X, 'y': round(y, 2), 'rot': 0, 'layer': 1}
        led_order.append((group, led, round(y, 2)))
        if led in PAIR:
            q, rsig, rvled = PAIR[led]
            layout[q]    = {'x': Q_X,  'y': round(y, 2), 'rot': 90, 'layer': 2}
            layout[rsig] = {'x': RS_X, 'y': round(y, 2), 'rot': 90, 'layer': 2}
            layout[rvled]= {'x': RV_X, 'y': round(y, 2), 'rot': 90, 'layer': 2}
        else:
            # 电源灯：RP 同 y，x=3535 远离 LED 列
            layout['RP1'] = {'x': Q_X, 'y': round(y, 2), 'rot': 90, 'layer': 2}
    if group != '电源':
        y -= CROSS   # 跨组距 192

json.dump(layout, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print(f'wrote {OUT}: entries={len(layout)}')
for ci, x, chips, ys, g in col_report:
    print(f'  C{ci} x={x:.0f}: ' + ' | '.join(f'{ch}@{yv:.1f}' for ch, yv in zip(chips, ys)) + f'  gap={g}')
print('LED 顺序:')
for grp, led, yy in led_order:
    print(f'  {yy:8.1f}  {led:20s} {grp}')
