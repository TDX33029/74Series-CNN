#!/usr/bin/env python3
"""B11-1_BUSFAB 完整阶段A+B 布局生成（纯离线）。

输入:  tools/B11_batch/data/B11-1_BUSFAB_board.json
输出:  tools/B11_batch/plans/B11-1_BUSFAB/layout.json

规则见 tools/layout_tools/FULL_AB_SPEC.md。板框/J 固定，不列入 layout。
"""
import json, re, collections, sys

BOARD = 'tools/B11_batch/data/B11-1_BUSFAB_board.json'
OUT   = 'tools/B11_batch/plans/B11-1_BUSFAB/layout.json'

b = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in b['comps']}


def nets(c):
    return {p['n']: p['net'] for p in c['pins']}


# ---------------------------------------------------------------------------
# 阶段 B: LED 单列 + Q/R/RP 背面，按 net 严格配对
# ---------------------------------------------------------------------------
# 20 个非电源 LED 全为控制语义，按子块分两段（11 + 9），再加电源 LEDP1（1）
LED_GROUPS = [
    # 组1: C1/C2/FC1 控制 (11)
    ['LED_C1_BUSY_N', 'LED_C1_MEM_NCE_B', 'LED_C1_MEM_NCE_Q',
     'LED_C1_MEM_NCE_W', 'LED_C1_MEM_REQ', 'LED_C1_MEM_WE',
     'LED_C2_BUSY_N', 'LED_C2_MEM_NCE_B', 'LED_C2_MEM_NCE_Q',
     'LED_C2_MEM_NCE_W', 'LED_FC1_BUSY_N'],
    # 组2: FC/LOAD/MEM_SEL/POOL 控制 (9)
    ['LED_FC_BUSY_N', 'LED_LOAD_EN', 'LED_MEM_SEL0', 'LED_MEM_SEL1',
     'LED_MEM_SEL2', 'LED_MEM_SEL3', 'LED_MEM_SEL4',
     'LED_POOL2_BUSY', 'LED_POOL_BUSY'],
    # 组3: 电源 (1)
    ['LEDP1'],
]
PITCH = 122.0      # 组内节距
GAP跨 = 192.0      # 跨组距
LED_X = 3845.5
Q_X = 3535.0
R_VLED_X = 3603.0
R_SIG_X = 3467.0
RP_X = 3535.0

# net 索引（配对严格来自 board.json 焊盘网络）
qs = [c for c in b['comps'] if c['des'].startswith('Q')]
rs = [c for c in b['comps'] if c['des'].startswith('R') and not c['des'].startswith('RP')]
rps = [c for c in b['comps'] if c['des'].startswith('RP')]
Q_by_p3 = collections.defaultdict(list)
R_by_p1 = collections.defaultdict(list)
R_by_p2 = collections.defaultdict(list)
for q in qs:
    Q_by_p3[nets(q)['3']].append(q['des'])
for r in rs:
    n = nets(r)
    R_by_p1[n['1']].append(r['des'])
    R_by_p2[n['2']].append(r['des'])

leds_all = [d for grp in LED_GROUPS for d in grp]
assert len(leds_all) == 21, len(leds_all)
assert set(leds_all) == set(c['des'] for c in b['comps'] if c['des'].startswith('LED'))
assert len(qs) == 20 and len(rs) == 40 and len(rps) == 1

layout = {}

y = -560.0
for gi, grp in enumerate(LED_GROUPS):
    for li, led in enumerate(grp):
        if li > 0:
            y -= PITCH
        layout[led] = {'x': LED_X, 'y': round(y, 2), 'rot': 0, 'layer': 1}
        if led == 'LEDP1':
            continue
        n = nets(comps[led])
        qcand = Q_by_p3.get(n['1'], [])
        assert len(qcand) == 1, (led, qcand)
        q = qcand[0]
        qb = nets(comps[q])['1']
        rv = R_by_p2.get(n['2'], [])
        rsg = R_by_p1.get(qb, [])
        assert len(rv) == 1 and len(rsg) == 1, (led, rv, rsg)
        layout[q]  = {'x': Q_X,      'y': round(y, 2), 'rot': 90, 'layer': 2}
        layout[rv[0]] = {'x': R_VLED_X, 'y': round(y, 2), 'rot': 90, 'layer': 2}
        layout[rsg[0]] = {'x': R_SIG_X,  'y': round(y, 2), 'rot': 90, 'layer': 2}
    if gi < len(LED_GROUPS) - 1:
        y -= GAP跨
assert abs(y - (-3140.0)) < 0.01, y   # LEDP1 落点校核
# RP 与电源灯同 y，远离 LED 列 (3845.5-3535=310.5 >= 300mil)
layout['RP1'] = {'x': RP_X, 'y': round(y, 2), 'rot': 90, 'layer': 2}
assert abs(comps['RP1']['x']-comps['LEDP1']['x']) >= 0  # 原板无意义，仅占位

# ---------------------------------------------------------------------------
# 阶段 A: U 分 4 列，全 rot90 / layer1
# ---------------------------------------------------------------------------
# 列 x 依据焊盘外沿净距选取（水平净距即最坏情况，>=20mil，与 y 无关）：
#   C1(PDIP-20 外沿±185.95) -> C2(DIP-16 ±181.5): 410-367.45=42.55
#   C2(DIP-16) -> C3(DIP-16): 400-363=37
#   C3(DIP-16) -> C4(PDIP-28 ±342.55): 545-524.05=20.95
COL_X = [380.0, 790.0, 1190.0, 1735.0]
# 每列自上而下（按排针理想 y 排序）；强连接同列
COLUMNS = [
    ['U12009', 'U12001', 'U12008'],            # 地址/存储选择锁存 (PDIP-20 x2 + DIP-16)
    ['U12003', 'U12002', 'U12006'],            # C1/C2 NCE + REG 组
    ['U12505', 'U12503', 'U12007'],            # BUSY / FC / ANY_CONV 组
    ['U12013', 'U12005'],                       # REGION 译码 + PDIP-28 主控
]
BODY_GAP = 10.0

# J net -> ideal y（与 pin_deviation.py 同法）
SKIP = {'GND', 'VCC', '+5V', '+VLED', 'VLED', '+3V3'}
j = next(c for c in b['comps'] if c['des'].startswith('J'))
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and p['net'].upper() not in SKIP:
        net_y[p['net']].append(p['y'])
net_y = {n: sum(v) / len(v) for n, v in net_y.items()}


def ideal_y(des):
    c = comps[des]
    jn = set(p['net'] for p in c['pins'] if p['net'] in net_y)
    return sum(net_y[n] for n in jn) / len(jn) if jn else None


def body_pad_ext(des):
    """rot90 后本体半高、焊盘 y 外沿半高（相对中心）。"""
    c = comps[des]
    m = re.search(r'L([\d.]+)-W([\d.]+)', c['fp'])
    L = float(m.group(1)) * 1000 / 25.4
    xoff = [p['x'] - c['x'] for p in c['pins']]
    pext = max(abs(min(xoff)), abs(max(xoff)))
    return L / 2.0, pext


for ci, col in enumerate(COLUMNS):
    halves = [body_pad_ext(d)[0] for d in col]
    # 相对坐标（顶片中心=0，向下递减）
    yrel = [0.0]
    for k in range(1, len(col)):
        d = halves[k - 1] + BODY_GAP + halves[k]
        yrel.append(yrel[-1] - d)
    # 整列中心对齐该列平均理想 y；并保证所有焊盘 y 在 [-3200,-60]
    ideals = [ideal_y(d) for d in col if ideal_y(d) is not None]
    center_ideal = sum(ideals) / len(ideals) if ideals else -1600.0
    offset = center_ideal - (yrel[0] + yrel[-1]) / 2.0
    # 夹紧：顶片焊盘上沿 <= -60，底片焊盘下沿 >= -3200
    top_pad_rel = yrel[0] + body_pad_ext(col[0])[1]
    bot_pad_rel = yrel[-1] - body_pad_ext(col[-1])[1]
    offset = min(offset, -60.0 - top_pad_rel)
    offset = max(offset, -3200.0 - bot_pad_rel)
    for des, yr in zip(col, yrel):
        layout[des] = {'x': COL_X[ci], 'y': round(offset + yr, 2), 'rot': 90, 'layer': 1}

# ---------------------------------------------------------------------------
# 完整性 / 自检
# ---------------------------------------------------------------------------
movable = set(c['des'] for c in b['comps'] if c['des'].startswith(('U', 'LED', 'Q', 'R')))
assert movable == set(layout), (sorted(movable - set(layout)), sorted(set(layout) - movable))
assert len(layout) == 11 + 21 + 20 + 40 + 1 == 93, len(layout)

json.dump(layout, open(OUT, 'w', encoding='utf-8'), indent=1, ensure_ascii=False)
print(f'wrote {OUT}: {len(layout)} entries (U11+LED21+Q20+R40+RP1); board/J excluded')

# 打印 LED/Q/R/RP 配对表（供报告）
print('\n=== LED 分组 / 配对 ===')
for grp in LED_GROUPS:
    for led in grp:
        la = layout[led]
        row = f'{led:20s} y={la["y"]:8.1f}'
        if led != 'LEDP1':
            n = nets(comps[led]); q = Q_by_p3[n['1']][0]; qb = nets(comps[q])['1']
            rv = R_by_p2[n['2']][0]; rsg = R_by_p1[qb][0]
            row += f'  Q={q:8s} Rvled={rv:8s} Rsig={rsg:8s}'
        else:
            row += '  RP=RP1'
        print(row)
    print('  --- 跨组 192 ---')

print('\n=== U 列 ===')
for ci, col in enumerate(COLUMNS):
    print(f'C{ci+1} x={COL_X[ci]:.0f}: ' + ', '.join(f'{d}@{layout[d]["y"]:.1f}' for d in col))
