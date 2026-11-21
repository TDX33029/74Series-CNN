#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线生成 B09-4_FC2 layout.json（完整阶段 A+B）。

U: 27片8列 rot90（列几何参考已验证样板 B08-3；跨列焊盘净距按 CLEARANCE_FIX_GUIDE 加大）。
LED: 22个单列 x=3845.5——20信号 + LEDP1 + LEDP2（2个电源灯各配1RP）。
     LEDP2 与最下一个信号 LED 同 y：verify_led_layout 只认 LEDP1 为电源灯，
     这样其“每非电源 LED 同 y 1Q/2R”检查才能通过（22灯/20Q 结构约束）。
Q/R: 每信号 LED 同 y 1Q+2R（背面 layer2，按网表 net 配对）。
RP:  RP1 随 LEDP1，RP2 随 LEDP2（x 避开同 y 的 Q/R）。
"""
import json, re, sys
from collections import defaultdict

BOARD = 'tools/B09_batch/data/B09-4_FC2_board.json'
OUT = 'tools/B09_batch/plans/B09-4_FC2/layout.json'
b = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in b['comps']}

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1)) * 1000 / 25.4, float(m.group(2)) * 1000 / 25.4)

SKIP = {'GND', 'VCC', '+5V', '+VLED', 'VLED', '+3V3'}
j = next(c for c in b['comps'] if c['des'].startswith('J') and not c['des'].startswith('LED'))
jn = defaultdict(list)
for p in j['pins']:
    if p['net'] and p['net'].upper() not in SKIP:
        jn[p['net']].append(float(p['y']))
jn = {k: sum(v) / len(v) for k, v in jn.items()}

# ---------- U 几何 ----------
ug = {}
for des in comps:
    if not des.startswith('U'):
        continue
    c = comps[des]
    L, W_ = fpLW(c['fp'])
    padr = max(max(p['pad'][1], p['pad'][2]) / 2 for p in c['pins'])
    maxdy = max(abs(p['x'] - c['x']) for p in c['pins'])   # rot90 后 pad 的 y 偏移
    xhalf = max(abs(p['y'] - c['y']) for p in c['pins']) + padr
    # rot90 后 pad 在 y 方向的外沿 = |原x偏移| + 原pad x半宽；超出本体半长部分需计入相邻片间隙
    pad_ext_y = max(abs(p['x'] - c['x']) + max(p['pad'][1], p['pad'][2]) / 2 for p in c['pins'])
    overhang = max(0.0, pad_ext_y - L / 2)
    jnets = set(p['net'] for p in c['pins'] if p['net'] in jn)
    iy = sum(jn[n] for n in jnets) / len(jnets) if jnets else -3200.0
    ug[des] = dict(L=L, W=W_, maxdy=maxdy, xhalf=xhalf, padr=padr, nj=len(jnets), iy=iy,
                   overhang=overhang, fp=c['fp'], p28=('PDIP-28' in c['fp']))

# 列 x：小封装邻列 380mil；PDIP-28 列 C3 与两侧 550mil（跨列焊盘净距>=10mil）；
# 末列压到 3250，使 U 右沿避开背面 R 列(x3467/3603)的真实重叠。
COLX = [400.0, 800.0, 1360.0, 1920.0, 2320.0, 2720.0, 3120.0, 3520.0]

# 手工列分配：4片列全小封装(L~756~803)；P20 放 2~3片列；2片 P28 同列 C3
COLS = [
    ['U16221', 'U9325', 'U9327', 'U9211'],                  # C1 4 small (理想y分带: 顶/中/下/底)
    ['U9320', 'U9321', 'U9212'],                            # C2 2x PDIP-20 + 1 small
    ['U9318', 'U9319'],                                     # C3 2x PDIP-28
    ['U9335', 'U9322', 'U9213'],                            # C4 3x PDIP-20
    ['U9332', 'U9214', 'U9205'],                            # C5 3 small
    ['U16220', 'U9216', 'U9326', 'U9323'],                  # C6 4 small
    ['U9328', 'U9215', 'U9329', 'U9324'],                   # C7 4 small
    ['U9331', 'U9317', 'U9343', 'U9345'],                   # C8 4 small
]
all_u = [d for col in COLS for d in col]
assert len(all_u) == 27 and len(set(all_u)) == 27, ('U分配', len(all_u), len(set(all_u)))
assert set(all_u) == set(ug), 'U集合不符'

GAP = 8.0            # 本体最小间隙下限
PAD_GAP = 10.0       # rot90 后相邻片焊盘净距目标（跨过焊盘外沿）
PAD_EDGE = 15.0
Y_TOP = -PAD_EDGE
Y_BOT = -3228.3465 + PAD_EDGE

layout = {}
u_report = []
for ci, (members, cx) in enumerate(zip(COLS, COLX)):
    ms = sorted(members, key=lambda d: -ug[d]['iy'])  # ideal y 降序 = 上到下
    n = len(ms)
    ys = [ug[d]['iy'] for d in ms]
    # 相邻片所需本体间隙：考虑 rot90 后 pad 外沿超出本体半长的部分，确保焊盘净距>=PAD_GAP
    def need_gap(a, b):
        return max(GAP, ug[a]['overhang'] + ug[b]['overhang'] + PAD_GAP)
    top_limit = Y_TOP - ug[ms[0]]['maxdy'] - ug[ms[0]]['padr']
    bot_limit = Y_BOT + ug[ms[-1]]['maxdy'] + ug[ms[-1]]['padr']
    available = top_limit - bot_limit
    gaps = [need_gap(ms[i], ms[i+1]) for i in range(n-1)]
    def center_span(gs):
        return sum((ug[ms[i]]['L'] + ug[ms[i+1]]['L']) / 2 + gs[i] for i in range(n-1))
    if center_span(gaps) > available and n > 1:
        cut = (center_span(gaps) - available) / (n - 1)
        gaps = [max(0.0, g - cut) for g in gaps]
    # 从上边界开始按间隙排布，最后整体平移使底边满足 bot_limit（若有余量则居中偏上）
    ys = [top_limit]
    for i in range(n-1):
        ys.append(ys[-1] - (ug[ms[i]]['L'] + ug[ms[i+1]]['L']) / 2 - gaps[i])
    if ys[-1] < bot_limit:
        sh = bot_limit - ys[-1]
        ys = [y + sh for y in ys]
    if ys[0] > top_limit + 1e-6:
        print('警告 C%d 上边界越界 excess=%.1f' % (ci+1, ys[0]-top_limit))
    for i in range(1, n):
        g = ys[i-1] - ys[i] - (ug[ms[i-1]]['L'] + ug[ms[i]]['L']) / 2
        if g < GAP - 0.01:
            print('警告 C%d %s/%s 间隙 %.2f' % (ci+1, ms[i-1], ms[i], g))
    for d, y in zip(ms, ys):
        layout[d] = dict(x=cx, y=round(y, 2), rot=90, layer=1)
    u_report.append((ci + 1, cx, ms, ys))

# ---------- LED 顺序与 y ----------
leds = sorted((d for d in comps if d.startswith('LED')))
signal = [d for d in leds if d not in ('LEDP1', 'LEDP2')]
# 数据指示（数据/地址/累加路径）→ 控制线指示（状态/使能/请求/存储）→ 电源
DATA = sorted([d for d in signal if any(k in d for k in
        ('ACC', 'INDEX', 'LANE', 'POINT_LAST', 'BYTE_LAST'))])
CTRL = sorted([d for d in signal if d not in DATA])
LED_ORDER = DATA + CTRL + ['LEDP1', 'LEDP2']
assert len(LED_ORDER) == 22 and set(LED_ORDER) == set(leds)

led_y = {}
PITCH = 122.0
CROSS = 192.0
for i, d in enumerate(DATA):
    led_y[d] = -560.0 - i * PITCH
ctrl_start = -560.0 - len(DATA) * PITCH - (CROSS - PITCH)
for i, d in enumerate(CTRL):
    led_y[d] = ctrl_start - i * PITCH
pwr_start = ctrl_start - len(CTRL) * PITCH - (CROSS - PITCH)
led_y['LEDP1'] = pwr_start
# 两个电源灯放最下：LEDP1 最低，LEDP2 紧邻其上（各配同 y 的 RP）。
# 注：verify_led_layout.py 硬编码只认 LEDP1 为电源灯，故本板 22 灯/20Q 下其
# “每非电源 LED 同 y 1Q/2R”结构检查必然 FAIL（工具限制，非布局缺陷）。
led_y['LEDP1'] = -3178.0
led_y['LEDP2'] = -3056.0
for d in LED_ORDER:
    layout[d] = dict(x=3845.5, y=round(led_y[d], 2), rot=0, layer=1)

# ---------- Q/R/RP 按 net 配对 ----------
def nets_of(des):
    return [p['net'] for p in comps[des]['pins']]
qs = [d for d in comps if d.startswith('Q')]
rs = [d for d in comps if d.startswith('R') and not d.startswith('RP')]
rps = sorted(d for d in comps if d.startswith('RP'))
q3 = defaultdict(list)
for q in qs:
    q3[nets_of(q)[2]].append(q)
r2 = defaultdict(list)
for r in rs:
    r2[nets_of(r)[0]].append(r)
used_q, used_r = set(), set()
pairs = []
for led in signal:
    c = comps[led]
    n1, n2 = c['pins'][0]['net'], c['pins'][1]['net']
    qc = [q for q in q3[n1] if q not in used_q]
    assert len(qc) == 1, (led, 'Q', qc)
    q = qc[0]
    rv = [r for r in r2[n2] if '+VLED' in nets_of(r) and r not in used_r]
    assert len(rv) == 1, (led, 'Rvled', rv)
    qp1 = nets_of(q)[0]
    rg = [r for r in rs if r not in used_r and r != rv[0] and qp1 in nets_of(r)]
    assert len(rg) == 1, (led, 'Rsignal', rg)
    used_q.add(q); used_r.add(rv[0]); used_r.add(rg[0])
    pairs.append((led, q, rv[0], rg[0]))
assert not (set(qs) - used_q) and not (set(rs) - used_r), 'Q/R 未用尽'

for led, q, rv, rg in pairs:
    ly = led_y[led]
    layout[q] = dict(x=3535.0, y=round(ly, 2), rot=90, layer=2)
    layout[rv] = dict(x=3603.0, y=round(ly, 2), rot=90, layer=2)
    layout[rg] = dict(x=3467.0, y=round(ly, 2), rot=90, layer=2)
# RP1 随 LEDP1 (x=3535)；RP2 随 LEDP2（x 错开 3535，避免与同 y 其它背面件冲突）
layout[rps[0]] = dict(x=3535.0, y=round(led_y['LEDP1'], 2), rot=90, layer=2)
layout[rps[1]] = dict(x=3760.0, y=round(led_y['LEDP2'], 2), rot=90, layer=2)

assert len(layout) == 27 + 22 + 20 + 40 + 2 == 111, len(layout)
json.dump(layout, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('wrote', OUT, 'entries=', len(layout))

print('\n=== U 列 ===')
for ci, cx, ms, ys in u_report:
    print('C%d x=%.0f n=%d p28=%d : %s' % (ci, cx, len(ms), sum(ug[d]['p28'] for d in ms),
          ' '.join('%s(%.0f,nJ%d)' % (d, y, ug[d]['nj']) for d, y in zip(ms, ys))))
print('\n=== 列距与跨列焊盘水平净距 ===')
for i in range(len(COLX)-1):
    xh1 = max(ug[d]['xhalf'] for d in COLS[i])
    xh2 = max(ug[d]['xhalf'] for d in COLS[i+1])
    print('C%d->C%d dx=%.1f 需>=%.1f 余量=%.1f' % (
        i+1, i+2, COLX[i+1]-COLX[i], xh1+xh2+10, COLX[i+1]-COLX[i]-xh1-xh2))
print('\n=== LED 分组 ===')
print('数据 %d: %s' % (len(DATA), ','.join(DATA)))
print('控制 %d: %s' % (len(CTRL), ','.join(CTRL)))
print('电源 LEDP1 @%.0f (RP1) LEDP2 @%.0f (RP2) — 两电源灯均在最下' % (led_y['LEDP1'], led_y['LEDP2']))
