#!/usr/bin/env python3
"""离线生成 B09-1_FC2 layout.json（完整阶段 A+B）。
U: 32片9列 rot90；LED: 21个单列 x=3845.5；Q/R/RP: 背面 layer2 按 net 配对。
"""
import json, re, sys
from collections import defaultdict

BOARD = 'tools/B09_batch/data/B09-1_FC2_board.json'
OUT = 'tools/B09_batch/plans/B09-1_FC2/layout.json'
b = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in b['comps']}

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1)) * 1000 / 25.4, float(m.group(2)) * 1000 / 25.4)

# ---------- J ideal y (与 pin_deviation.py 一致: net set 去重, 跳电源地) ----------
SKIP = {'GND', 'VCC', '+5V', '+VLED', 'VLED', '+3V3'}
j = next(c for c in b['comps'] if c['des'].startswith('J'))
jn = defaultdict(list)
for p in j['pins']:
    if p['net'] and p['net'].upper() not in SKIP:
        jn[p['net']].append(float(p['y']))
jn = {k: sum(v) / len(v) for k, v in jn.items()}

# ---------- U 几何 ----------
ugeo = {}
for des in comps:
    if not des.startswith('U'):
        continue
    c = comps[des]
    L, W_ = fpLW(c['fp'])
    padr = max(max(p['pad'][1], p['pad'][2]) / 2 for p in c['pins'])
    maxdy = max(abs(p['x'] - c['x']) for p in c['pins'])  # rot90 后 pad 的 y 偏移
    xhalf = max(abs(p['y'] - c['y']) for p in c['pins']) + padr  # rot90 后 pad 横向半宽
    jnets = set(p['net'] for p in c['pins'] if p['net'] in jn)
    iy = sum(jn[n] for n in jnets) / len(jnets) if jnets else -2000.0
    ugeo[des] = dict(L=L, W=W_, maxdy=maxdy, xhalf=xhalf, padr=padr, nj=len(jnets), iy=iy)

# U 列分配（按 nJ 降序靠左；PDIP-20 放入 3 片列；强连接相邻）
COLS = [
    ['U9286', 'U9284', 'U9287'],                       # C1 x380  nJ12 全 DIP-16
    ['U9298', 'U9308', 'U9288'],                       # C2 x778  PDIP-20x2 + DIP-16
    ['U16213', 'U16212', 'U16219', 'U16218'],          # C3 x1176 全 DIP-16
    ['U9292', 'U16204', 'U16215', 'U16214'],           # C4 x1574 DIP-16+PDIP-14+2DIP-16
    ['U16201', 'U9291', 'U9296', 'U9293'],             # C5 x1972 PDIP-14+3DIP-16
    ['U9305', 'U9306', 'U16216', 'U16217'],            # C6 x2370 全 DIP-16
    ['U16202', 'U16203', 'U9294', 'U9295'],            # C7 x2768 PDIP-14x2+DIP-16x2
    ['U9300', 'U9299', 'U9297'],                       # C8 x3166 PDIP-20x3
    ['U9307', 'U9290', 'U9289'],                       # C9 x3564 PDIP-20+DIP-16x2
]
COLX = [380.0, 778.0, 1176.0, 1574.0, 1972.0, 2370.0, 2768.0, 3166.0, 3564.0]
GAP = 8.0           # 列内本体间隙
PAD_EDGE = 15.0     # pad 外沿距板边距(>11.8,留余量)
Y_TOP = -PAD_EDGE
Y_BOT = -3228.3465 + PAD_EDGE

layout = {}
u_report = []
all_u = [d for col in COLS for d in col]
assert len(all_u) == 32 and len(set(all_u)) == 32, 'U 分配错误'
assert set(all_u) == {d for d in comps if d.startswith('U')}, 'U 集合不符'

for ci, (members, cx) in enumerate(zip(COLS, COLX)):
    ms = sorted(members, key=lambda d: -ugeo[d]['iy'])  # ideal y 降序 = 上到下
    n = len(ms)
    ys = [ugeo[d]['iy'] for d in ms]
    # 双向强制本体最小间隙，尽量贴近排针理想 y
    for i in range(1, n):
        need = ys[i-1] - (ugeo[ms[i-1]]['L'] + ugeo[ms[i]]['L']) / 2 - GAP
        if ys[i] > need:
            ys[i] = need
    for i in range(n-2, -1, -1):
        need = ys[i+1] + (ugeo[ms[i]]['L'] + ugeo[ms[i+1]]['L']) / 2 + GAP
        if ys[i] < need:
            ys[i] = need
    # 最小平移使列落在板内（保留 pad 余量），贴近信号源
    top_limit = Y_TOP - ugeo[ms[0]]['maxdy'] - ugeo[ms[0]]['padr']
    bot_limit = Y_BOT + ugeo[ms[-1]]['maxdy'] + ugeo[ms[-1]]['padr']
    if ys[0] - ys[-1] > top_limit - bot_limit:
        sys.exit('列 C%d 跨度 %.1f > 可用 %.1f' % (ci+1, ys[0]-ys[-1], top_limit-bot_limit))
    # shift 必须满足: ys[0]+shift <= top_limit 且 ys[-1]+shift >= bot_limit
    lo = bot_limit - ys[-1]
    hi = top_limit - ys[0]
    if lo > hi:
        sys.exit('列 C%d 无可行平移' % (ci+1))
    shift = lo if lo > 0 else (hi if hi < 0 else 0.0)  # 取最接近 0 的可行 shift
    ys = [y + shift for y in ys]
    assert ys[0] <= top_limit + 1e-6 and ys[-1] >= bot_limit - 1e-6, 'C%d 边界失败' % (ci+1)
    # 二次确认间隙
    for i in range(1, n):
        g = ys[i-1] - ys[i] - (ugeo[ms[i-1]]['L'] + ugeo[ms[i]]['L']) / 2
        assert g >= GAP - 0.01, 'C%d %s/%s 间隙不足 %.2f' % (ci+1, ms[i-1], ms[i], g)
    for d, y in zip(ms, ys):
        layout[d] = dict(x=cx, y=round(y, 2), rot=90, layer=1)
    u_report.append((ci+1, cx, ms, ys))

# ---------- LED 顺序与 y ----------
DATA = ['LED_DATA0', 'LED_FC2_BYTE0'] + [
    'LED_FC2_ACC%d' % k for k in (13, 14, 16, 17, 18, 20, 21, 23, 25, 26, 27)]
CTRL = ['LED_FC2_REQ_Q%d' % k for k in range(7)]
LED_ORDER = DATA + CTRL + ['LEDP1']
assert len(LED_ORDER) == 21 and set(LED_ORDER) == {d for d in comps if d.startswith('LED')}
led_y = {}
for i, d in enumerate(DATA):           # 数据 13 个：-560 .. -2024
    led_y[d] = -560.0 - i * 122.0
for j, d in enumerate(CTRL):           # 跨组距 192；控制 7 个：-2216 .. -2948
    led_y[d] = -2024.0 - 192.0 - j * 122.0
led_y['LEDP1'] = -2948.0 - 192.0       # 跨组距 192；电源 -3140
for d in LED_ORDER:
    layout[d] = dict(x=3845.5, y=led_y[d], rot=0, layer=1)

# ---------- Q/R/RP 按 net 配对 ----------
def nets_of(des):
    return [p['net'] for p in comps[des]['pins']]
qs = [d for d in comps if d.startswith('Q')]
rs = [d for d in comps if d.startswith('R') and not d.startswith('RP')]
rps = [d for d in comps if d.startswith('RP')]
q3 = defaultdict(list)
for q in qs:
    q3[nets_of(q)[2]].append(q)
r2 = defaultdict(list)
for r in rs:
    r2[nets_of(r)[0]].append(r)
used_q, used_r = set(), set()
pairs = []
for led in DATA + CTRL:  # 非电源 LED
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
    layout[q] = dict(x=3535.0, y=ly, rot=90, layer=2)
    layout[rv] = dict(x=3603.0, y=ly, rot=90, layer=2)   # VLED 电阻(右)
    layout[rg] = dict(x=3467.0, y=ly, rot=90, layer=2)   # 信号电阻(左)
for rp in rps:
    layout[rp] = dict(x=3535.0, y=led_y['LEDP1'], rot=90, layer=2)

# ---------- 写出 ----------
assert len(layout) == 32 + 21 + 20 + 40 + 1 == 114
json.dump(layout, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('wrote', OUT, 'entries=', len(layout))

print('\n=== U 列 ===')
for ci, cx, ms, ys in u_report:
    print('C%d x=%.0f n=%d : %s' % (ci, cx, len(ms),
          ' '.join('%s(%.0f,nJ%d)' % (d, y, ugeo[d]['nj']) for d, y in zip(ms, ys))))

print('\n=== 列距与跨列焊盘水平净距 ===')
for i in range(len(COLX)-1):
    xh1 = max(ugeo[d]['xhalf'] for d in COLS[i])
    xh2 = max(ugeo[d]['xhalf'] for d in COLS[i+1])
    print('C%d->C%d dx=%.1f  需>=%.1f  余量=%.1f' % (
        i+1, i+2, COLX[i+1]-COLX[i], xh1+xh2+10, COLX[i+1]-COLX[i]-xh1-xh2))

print('\n=== LED 分组 ===')
print('数据 %d: %s' % (len(DATA), ','.join(DATA)))
print('控制 %d: %s' % (len(CTRL), ','.join(CTRL)))
print('电源 1: LEDP1 @%.0f' % led_y['LEDP1'])
print('y 范围 [%.0f, %.0f]' % (led_y['LEDP1'], led_y[DATA[0]]))
