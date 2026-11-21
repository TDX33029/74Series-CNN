# -*- coding: utf-8 -*-
"""B06-5_CONV2 离线摆放规划生成器（只用数据包 JSON，不碰 EDA）。

布局结构（全部由数据包实测焊盘推导）：
  - 板框 x[0,3937] y[-3228,0]；J20505 排针两列 x=45/145，y[-3170,-70]，不动。
  - 芯片 28 片正面：7 竖列(rot=90, 2~3片/列) + 底带 2 行 x 4 片(rot=0)。
    纯竖排 7 列 x 4 片不可行：2 片 PDIP-20(hc=450) 加入 4 片列后列高 3246>3204。
  - LED 21 颗正面 rot=0 单列 x=3845：从下往上 电源(1)→控制(13)→数据(7)，
    组内节距 122，跨组中心距 192（=122+70）。
  - Q/R 全背面 layer=2：每非电源 LED 同 y 一行模块 R10k(x=3400)/Q(x=3520)/R1k(x=3640)；
    LEDP1 同 y 背面 RP1(x=3640)。模块归属按 pad.net 电气闭包。
"""
import json, collections

BASE = 'D:/Document/tempPrj/74Series-CNN/'
BOARD = BASE + 'tools/plan_work/data/B06-5_board.json'
OUT = BASE + 'tools/plan_work/B06-5_CONV2/plan.json'

bd = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in bd['comps']}

# ---------------- 焊盘实测几何（rot0 下的半跨/半长，pad缘含在内） ----------------
geom = {}
for des, c in comps.items():
    ox, oy = c['x'], c['y']
    hx = hy = 0.0
    hc_x = hc_y = 0.0
    rmax = 0.0
    for p in c['pins']:
        w, h = p['pad'][1], p['pad'][2]
        rmax = max(rmax, w / 2.0, h / 2.0)
        d = abs(((p.get('rot', 0) % 180) + 180) % 180)
        hw, hh = (w / 2.0, h / 2.0) if (d < 45 or d > 135) else (h / 2.0, w / 2.0)
        hx = max(hx, abs(p['x'] - ox) + hw)
        hy = max(hy, abs(p['y'] - oy) + hh)
    # pad 中心半跨（不含焊盘半径）：取焊盘中心极值
    xs = [p['x'] - ox for p in c['pins']]
    ys = [p['y'] - oy for p in c['pins']]
    hc_x = max(abs(min(xs)), abs(max(xs))) if xs else 0.0
    hc_y = max(abs(min(ys)), abs(max(ys))) if ys else 0.0
    geom[des] = dict(hx=hx, hy=hy, hc_x=hc_x, hc_y=hc_y, r=rmax)

# ---------------- 电气闭包：LED -> (Q, R_anode, R_base) ----------------
netpads = collections.defaultdict(list)
for des, c in comps.items():
    for i, p in enumerate(c['pins']):
        if p.get('net'):
            netpads[p['net']].append((des, i))

modules = {}   # led_des -> dict(q=, r_anode=, r_base=)
for des, c in comps.items():
    if not des.startswith('LED') or des.startswith('LEDP'):
        continue
    nets = set(p.get('net') for p in c['pins'] if p.get('net'))
    q = None
    for n in nets:
        for (d2, i) in netpads[n]:
            if d2 != des and d2.startswith('Q'):
                q = d2
                break
    assert q, 'LED %s 无 Q' % des
    qnets = set(p['net'] for p in comps[q]['pins'] if p.get('net'))
    r_anode = None
    for n in nets:
        for (d2, i) in netpads[n]:
            if d2 != des and d2.startswith('R') and d2 != q:
                r_anode = d2
    assert r_anode, 'LED %s 无阳极 R' % des
    # 基极 R：与 Q 任一非GND焊盘共享网络的 R（排除阳极 R）
    r_base = None
    for n in qnets - {'GND'}:
        for (d2, i) in netpads[n]:
            if d2.startswith('R') and d2 not in (r_anode,):
                r_base = d2
    assert r_base, 'Q %s 无基极 R' % q
    modules[des] = dict(q=q, r_anode=r_anode, r_base=r_base)

assert len(modules) == 20, len(modules)
used = set()
for m in modules.values():
    for k in ('q', 'r_anode', 'r_base'):
        assert m[k] not in used, m[k]
        used.add(m[k])
assert len(used) == 60

# ---------------- LED 分组（位号语义） ----------------
power = ['LEDP1']
control = ['LED_ACC14', 'LED_ACC17', 'LED_ACC24', 'LED_CNT_RESET_N', 'LED_MEM_STAT_NWE',
           'LED_OC_EN', 'LED_OC_LAST_LO_N', 'LED_OC_PE_N', 'LED_OUT_STB', 'LED_REQ_QSTB',
           'LED_SP_LAST', 'LED_SP_LAST_LO_N', 'LED_SP_PE_N']
data = ['LED_ADD_SEL0', 'LED_ADD_SEL1', 'LED_INA_C1', 'LED_IN_ADDR10',
        'LED_IN_ADDR4', 'LED_IN_ADDR5', 'LED_IN_ADDR6']
all_leds = [c['des'] for c in bd['comps'] if c['des'].startswith('LED')]
assert sorted(power + control + data) == sorted(all_leds)

# ---------------- 布局常量 ----------------
LED_X = 3845.0
LED_PITCH = 122.0
GROUP_GAP = 192.0            # 跨组中心距 = 122 + 70
LED_Y_PWR = -3146.0

# 芯片竖列：x（列距=左hx+右hx+最大焊盘+6+12，按实测 hx）
C1_X, C2_X, C3_X, C4_X, C5_X, C6_X, C7_X = 381.0, 847.7, 1306.2, 1750.3, 2194.4, 2638.5, 3097.9
ROW_GAP = 82.0               # 列内中心距 = hc上+hc下+82（任务书 80~85）
TOP_MARGIN = 12.5            # 顶部焊盘缘距板框

# 底带（rot=0 两行，行距=hy+hy+最大焊盘+6+12=444；行内距=350+350+63+18=781）
BAND_ROW1_Y, BAND_ROW2_Y = -2590.0, -3034.0
BAND_X = [575.0, 1356.0, 2137.0, 2918.0]

# 背面模块三列 x
R10K_X, Q_X, R1K_X = 3400.0, 3520.0, 3640.0

placements = []  # [des, x, y, rot, layer]


def put(des, x, y, rot, layer):
    placements.append(dict(des=des, x=round(float(x), 2), y=round(float(y), 2),
                           rot=int(rot) % 360, layer=int(layer)))


# ---------------- 芯片 ----------------
# c1 计数器(HC161)：U8001(OC计数) U8013(SP计数低) U8014(SP计数高)
# 竖放后 y 半长 = rot0 的 hx（含焊盘缘），中心半长 = rot0 的 hc_x
def vcol(des_list, top_margin=TOP_MARGIN):
    ys = []
    y = -(top_margin + geom[des_list[0]]['hx'])     # 竖放: 半长 = rot0 的 hx
    ys.append(round(y, 2))
    for prev, cur in zip(des_list, des_list[1:]):
        pitch = geom[prev]['hc_x'] + geom[cur]['hc_x'] + ROW_GAP   # 竖放: hc半长 = rot0 hc_x
        y = y - pitch
        ys.append(round(y, 2))
    return ys

cols = [
    (C1_X, ['U8001', 'U8013', 'U8014']),
    (C2_X, ['U8002', 'U8015']),
    (C3_X, ['U8026', 'U8033', 'U8043']),
    (C4_X, ['U8029', 'U8034', 'U8046']),
    (C5_X, ['U8038', 'U8039', 'U8049']),
    (C6_X, ['U8044', 'U8047', 'U8050']),
    (C7_X, ['U8048', 'U8051', 'U8156']),   # 孤立 HC04 放最后列最后位
]
for x, lst in cols:
    for des, y in zip(lst, vcol(lst)):
        put(des, x, y, 90, 1)

# 底带：行1 IN/W地址通路 (U8031,U8041 -> U8125 -> U8129)；行2 MX2 通路 (U8032,U8042 -> U8126 -> U8130)
for des, x in zip(['U8031', 'U8041', 'U8125', 'U8129'], BAND_X):
    put(des, x, BAND_ROW1_Y, 0, 1)
for des, x in zip(['U8032', 'U8042', 'U8126', 'U8130'], BAND_X):
    put(des, x, BAND_ROW2_Y, 0, 1)

# ---------------- LED（正面 rot=0 单列，从下往上 电源->控制->数据） ----------------
put('LEDP1', LED_X, LED_Y_PWR, 0, 1)
y = LED_Y_PWR + GROUP_GAP
for des in control:
    put(des, LED_X, round(y, 2), 0, 1)
    y += LED_PITCH
y += (GROUP_GAP - LED_PITCH)
for des in data:
    put(des, LED_X, round(y, 2), 0, 1)
    y += LED_PITCH

# ---------------- 背面 Q/R/RP 模块行 ----------------
put('RP1', R1K_X, LED_Y_PWR, 90, 2)          # LEDP1 同 y 背面 RP1
for led, yy in [(d, LED_Y_PWR + GROUP_GAP + i * LED_PITCH) for i, d in enumerate(control)] + \
               [(d, LED_Y_PWR + GROUP_GAP + len(control) * LED_PITCH + (GROUP_GAP - LED_PITCH) + j * LED_PITCH)
                for j, d in enumerate(data)]:
    m = modules[led]
    put(m['r_base'], R10K_X, round(yy, 2), 90, 2)
    put(m['q'], Q_X, round(yy, 2), 0, 2)
    put(m['r_anode'], R1K_X, round(yy, 2), 90, 2)

# ---------------- 校验 & 输出 ----------------
need = set(comps) - {'J20505'}
got = set(p['des'] for p in placements)
assert got == need, ('missing', sorted(need - got), 'extra', sorted(got - need))
assert len(placements) == len(need) == 110, len(placements)

plan = {
    'board': 'B06-5_CONV2',
    'pcbUuid': '8f37d401e8303546',
    'placements': placements,
    'ledGroups': {'power': power, 'control': control, 'data': data},
    'notes': ('B06-5_CONV2 离线规划：28芯片=7竖列(rot90,2~3片/列,列距按实测hx+最大焊盘+6+12) '
              '+ 底带2行x4(rot0, 纯竖排7列x4因2片PDIP20列高3246>3204不可行)；'
              'LED 21颗正面rot0单列x=3845 从下往上 电源LEDP1(-3146)->控制13(-2954..-1490)->数据7(-1298..-566) '
              '组内节距122 跨组192；Q/R全背面同LED y (R10k@3400/Q@3520/R1k@3640, rot90/0/90)，'
              'LEDP1同y背面RP1；模块归属按pad.net电气闭包；J20505排针不动。')
}
json.dump(plan, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('placements:', len(placements))
print('written', OUT)
for p in placements:
    if p['des'].startswith('U'):
        print('  %-7s x=%-8.1f y=%-9.1f rot=%d' % (p['des'], p['x'], p['y'], p['rot']))
