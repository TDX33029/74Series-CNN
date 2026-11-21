#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Generate B12-1_HOSTIO full stage A+B layout.json (offline, from board.json net connectivity)."""
import json, sys

board = json.load(open(sys.argv[1], encoding='utf-8'))
out = sys.argv[2]
comps = {c['des']: c for c in board['comps']}

layout = {}

def place(des, x, y, rot, layer):
    assert des in comps, des
    assert des not in layout, des
    layout[des] = {'x': float(x), 'y': float(y), 'rot': rot, 'layer': layer}

# ---------------- Stage A: 5 U, 3 columns, all rot90 layer1 ----------------
# C1 x=400 : two DIP-14s (short body, pin-deviation minimal)
place('U10002', 400, -1095, 90, 1)   # ideal -1095
place('U10001', 400, -1875, 90, 1)   # ideal -1710, shifted 165 for >=10mil body/pad gap
# C2 x=850 : two PDIP-20s (address path: U10006 + U10009)
place('U10006', 850, -1327, 90, 1)   # ideal -1327
place('U10009', 850, -2377, 90, 1)   # ideal -1503, shifted 874 for >=10mil body/pad gap
# C3 x=1300 : one PDIP-20 (memory control)
place('U10007', 1300, -1663, 90, 1)  # ideal -1663

# ---------------- Stage B: LEDs (x=3845, rot0, layer1) ----------------
# 21 LED pitch 122 / cross-group 192: data(11) top -> control(9) -> power LEDP1
LED_ORDER = [
    # data / status group (11)
    'LED_ERROR_CODE0','LED_ERROR_CODE1','LED_ERROR_CODE2','LED_ERROR_CODE3',
    'LED_IMAGE_READY','LED_LED_IMAGE_READY','LED_MODEL_READY','LED_LED_MODEL_READY',
    'LED_IMAGE_DONE_N','LED_MODEL_DONE_N','LED_START',
    # control group (9)
    'LED_MEM_SEL0','LED_MEM_SEL1','LED_MEM_SEL2','LED_MEM_SEL3','LED_MEM_SEL4',
    'LED_LOAD_EN','LED_LOAD_NOE','LED_CLK','LED_RESET_N',
]
ys = []
y = -560.0
for i in range(21):
    ys.append(y)
    # gap after last data LED (i=10) and last control LED (i=19) is the 192mil cross-group gap
    y -= 192.0 if i in (10, 19) else 122.0
assert round(ys[20]) == -3140, ys[20]
led_y = {des: ys[i] for i, des in enumerate(LED_ORDER)}
led_y['LEDP1'] = ys[20]
for des, yy in led_y.items():
    place(des, 3845.0, yy, 0, 1)

# ---------------- Q/R pairing strictly by net connectivity ----------------
# Each signal LED: 1 Q @x3535, 2 R (R_base @x3467, R_vled @x3603), all rot90 layer2
PAIR = {
 'LED_ERROR_CODE0':      ('Q12006', 'R12012',  'R12011'),
 'LED_ERROR_CODE1':      ('Q12007', 'R12014',  'R12013'),
 'LED_ERROR_CODE2':      ('Q12008', 'R12016',  'R12015'),
 'LED_ERROR_CODE3':      ('Q12009', 'R12018',  'R12017'),
 'LED_IMAGE_READY':      ('Q20061', 'R30122',  'R30121'),
 'LED_LED_IMAGE_READY':  ('Q20071', 'R30142',  'R30141'),
 'LED_MODEL_READY':      ('Q20062', 'R30124',  'R30123'),
 'LED_LED_MODEL_READY':  ('Q20072', 'R30144',  'R30143'),
 'LED_IMAGE_DONE_N':     ('Q20066', 'R30132',  'R30131'),
 'LED_MODEL_DONE_N':     ('Q20068', 'R30136',  'R30135'),
 'LED_START':            ('Q20070', 'R30140',  'R30139'),
 'LED_MEM_SEL0':         ('Q12001', 'R12002',  'R12001'),
 'LED_MEM_SEL1':         ('Q12002', 'R12004',  'R12003'),
 'LED_MEM_SEL2':         ('Q12003', 'R12006',  'R12005'),
 'LED_MEM_SEL3':         ('Q12004', 'R12008',  'R12007'),
 'LED_MEM_SEL4':         ('Q12005', 'R12010',  'R12009'),
 'LED_LOAD_EN':          ('Q20058', 'R30116',  'R30115'),
 'LED_LOAD_NOE':         ('Q20067', 'R30134',  'R30133'),
 'LED_CLK':              ('Q20059', 'R30118',  'R30117'),
 'LED_RESET_N':          ('Q20060', 'R30120',  'R30119'),
}
for led, (q, rb, rv) in PAIR.items():
    yy = led_y[led]
    place(q, 3535.0, yy, 90, 2)
    place(rb, 3467.0, yy, 90, 2)
    place(rv, 3603.0, yy, 90, 2)

# The 21st Q (Q1) is a physically parallel duplicate of Q20071 on net $2N564/$2N566
# (both drive LED_LED_IMAGE_READY) -> place on same y, offset left to avoid overlap.
place('Q1', 3250.0, led_y['LED_LED_IMAGE_READY'], 90, 2)

# RP with power LED at x=3535 (far from LED column x3845)
place('RP1', 3535.0, led_y['LEDP1'], 90, 2)

# ---------------- 30 extra R: pull/pull-down, place at logically related LED y ----
# back layer2, x columns 2850..3150 (60mil pitch) so they never touch the standard Q/R.
EXTRA_X = [2850.0, 2910.0, 2970.0, 3030.0, 3090.0, 3150.0]
EXTRA = {
 'LED_RESET_N':         ['R1','R10001'],
 'LED_START':           ['R2','R10002'],
 'LED_CLK':             ['R3','R10003','R4','R10004','R5','R10005'],
 'LED_LOAD_EN':         ['R10006','R6','R10007'],
 'LED_LOAD_NOE':        ['R7','R10008'],
 'LED_MEM_SEL0':        ['R8','R10011'],
 'LED_MEM_SEL1':        ['R9','R10012'],
 'LED_MEM_SEL2':        ['R10','R10013'],
 'LED_MEM_SEL3':        ['R11','R10014'],
 'LED_MEM_SEL4':        ['R12','R10015'],
 'LED_IMAGE_DONE_N':    ['R10009'],
 'LED_MODEL_DONE_N':    ['R10010'],
 'LED_LED_IMAGE_READY': ['R10021'],
 'LED_LED_MODEL_READY': ['R10022'],
 'LEDP1':               ['R10016'],
}
for led, rs in EXTRA.items():
    for k, r in enumerate(rs):
        place(r, EXTRA_X[k], led_y[led], 90, 2)

# ---------------- remaining non-fixed front components D/SW/X ----------------
# (board has Dx4, SWx1, Xx1; they are NOT fixed per spec, so they must also be on-board
#  for strict_check_all 越界=0. Kept at original rot/layer, placed in open top-middle area.)
place('X10001', 1750.0, -400.0, 0, 1)
place('SW10001', 2150.0, -400.0, 0, 1)
place('D1',      2400.0, -400.0, 0, 1)
place('D10001',  2650.0, -400.0, 0, 1)
place('D10006',  2900.0, -400.0, 0, 1)
place('D10007',  3150.0, -400.0, 0, 1)

# ---------------- sanity: all movables covered, fixed objects untouched ----------------
movable = [d for d in comps if d != 'J21101']
missing = sorted(set(movable) - set(layout))
print('movable', len(movable), 'placed', len(layout), 'missing', missing)
assert not missing

json.dump(layout, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('wrote', out)
