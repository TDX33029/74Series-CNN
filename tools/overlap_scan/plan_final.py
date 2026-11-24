#!/usr/bin/env python3
"""三块板最终排布计划 + 离线全量校验（真实焊盘几何）。

焊盘尺寸说明：dump 的 width/height 是全局轴向尺寸，但单位混杂——
小于 10 的数值是 mm（需 ×39.3701），其余为 mil。例：
  74HC138 焊盘 width=71.9 / height=1.46  → 71.9 x 57.5 mil（1.83 x 1.46 mm）
  EPROM   焊盘 width=70.9 / height=1.8   → 70.9 x 70.9 mil
  SN74HC08 焊盘 width=1.6  / height=63   → 63 x 63 mil

规则：
  - 芯片列内按本体面积(L×W)降序、从板顶 y=+4 向下堆叠；
    相邻芯片距离 = max(本体半长之和+3.5, 焊盘y跨度半和+10.5)。
  - x 取列中心；LED 全部不动。
  - PCB28: EPROM 独占 COL7（焊盘 ±342.5mil，左右需 ≥542.3mil 间隔）；
    R/Q 背面带整体左移 53.5mil 以嵌入新增 COL8 的两条焊盘行之间。
  - PCB28 的 U8140 横放保持原位（其焊盘把 COL3/COL5 压到 2685 可用高度）。
输出: tools/overlap_scan/plan_final_<board>.json
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
GAP, PAD_GAP, TOP_Y = 3.5, 10.5, 4.0
BOARD = {'minX': -5.0, 'maxX': 3942.0, 'minY': -3233.35, 'maxY': 5.0}
MM2MIL = 39.3700787

PLANS = {
    'PCB88': {
        'cols': {11: (3097.9, ['U8048', 'U8051', 'U8156'])},
        'passive_dx': 0.0,
    },
    'PCB107': {
        'cols': {
            0: (381.3, ['U7049', 'U7052', 'U7053']),
            1: (756.9, ['U7054', 'U7059', 'U7060']),
            2: (1115.1, ['U7051', 'U7055', 'U7056', 'U7057']),
            3: (1475.9, ['U7058', 'U7061', 'U7062', 'U7063']),
            4: (1998.9, ['U7077', 'U7078']),
            5: (2690.1, ['U7079', 'U7080']),
            6: (3218.7, ['U7186', 'U7085', 'U7064', 'U7067']),
        },
        'passive_dx': 0.0,
    },
    'PCB28': {
        'cols': {
            0: (450.0, ['U15012', 'U8138', 'U8137', 'U8139']),
            1: (865.0, ['U8134', 'U8135', 'U8136']),
            2: (1265.0, ['U8007', 'U8009', 'U8011', 'U8141']),
            3: (1667.7, ['U8008', 'U8010']),            # U8140 限制列高
            5: (2085.2, ['U8148', 'U8016', 'U8019']),
            6: (2477.0, ['U8142', 'U8017', 'U8018']),
            7: (3019.5, ['U8132', 'U8133']),            # 2 EPROM 独占
            8: (3563.0, ['U8143', 'U8155', 'U8020']),   # 新增右列
        },
        'passive_dx': -53.55,
    },
}


def load(name):
    return json.load(open(os.path.join(DATA, f'{name}_dump.json'), encoding='utf-8'))


DM = json.load(open(os.path.join(HERE, 'device_size_map.json'), encoding='utf-8'))


def body_of(c):
    info = DM[c['device']]
    L = info.get('bodyL') or info['sx']
    Wd = info.get('bodyW') or info['sy']
    r = int(round(c['rotation'] or 0)) % 360
    return (Wd, L) if r in (90, 270) else (L, Wd)


def pad_wh(p):
    """返回焊盘全局轴向尺寸 (x_ext, y_ext)，单位 mil。"""
    def conv(v):
        return v * MM2MIL if v < 10.0 else v
    return conv(p['width']), conv(p['height'])


def span_y(c):
    """焊盘区间在 y 向的总跨度（含半个焊盘高）。"""
    pads = c.get('pads') or []
    if not pads:
        return body_of(c)[1]
    lo = min(p['y'] - pad_wh(p)[1] / 2.0 for p in pads)
    hi = max(p['y'] + pad_wh(p)[1] / 2.0 for p in pads)
    return hi - lo


def rect_sep(ax, ay, awx, awy, bx, by, bwx, bwy):
    """两个轴对齐矩形的最近间距（负值表示重叠量）。"""
    dx = abs(ax - bx) - (awx + bwx) / 2.0
    dy = abs(ay - by) - (awy + bwy) / 2.0
    if dx > 0 and dy > 0:
        return math.hypot(dx, dy)
    if dx > 0:
        return dx
    if dy > 0:
        return dy
    return max(dx, dy)


def build(name):
    d = load(name)
    comps = {c['designator']: c for c in d['components']}
    plan = {'chips': {}, 'passives': {}}
    cfg = PLANS[name]
    for ci, (xs, members) in cfg['cols'].items():
        items = sorted(members, key=lambda k: (-(body_of(comps[k])[0] *
                                                 body_of(comps[k])[1]), k))
        prev = None
        for k in items:
            c = comps[k]
            w, h = body_of(c)
            sy = span_y(c)
            if prev is None:
                cy = TOP_Y - h / 2.0
            else:
                dd = max(h / 2.0 + prev['h'] / 2.0 + GAP,
                         sy / 2.0 + prev['sy'] / 2.0 + PAD_GAP)
                cy = prev['cy'] - dd
            plan['chips'][k] = {'x': round(xs, 3), 'y': round(cy, 3),
                                'dx': round(xs - c['x'], 3),
                                'dy': round(cy - c['y'], 3), 'col': ci}
            prev = {'cy': cy, 'h': h, 'sy': sy}
        bottom = prev['cy'] - max(prev['h'], prev['sy']) / 2.0
        print(f'  {name} COL{ci} x={xs}: {items} bottom={bottom:.1f}')
    if cfg['passive_dx']:
        for k, c in comps.items():
            if k.startswith('R') or k.startswith('Q'):
                plan['passives'][k] = {'dx': cfg['passive_dx'], 'dy': 0.0}
    for k, xy in cfg.get('extra', {}).items():
        c = comps[k]
        plan['chips'][k] = {'x': xy['x'], 'y': xy['y'],
                            'dx': round(xy['x'] - c['x'], 3),
                            'dy': round(xy['y'] - c['y'], 3), 'col': -1}
    return plan, d, comps


def validate(name, plan, d, comps):
    bad, outside, worst = [], [], []
    # 1) 本体盒（芯片，同层）
    boxes = []
    for k, c in comps.items():
        if not k.startswith('U'):
            continue
        w, h = body_of(c)
        dx = plan['chips'].get(k, {}).get('dx', 0.0)
        dy = plan['chips'].get(k, {}).get('dy', 0.0)
        cx, cy = c['x'] + dx, c['y'] + dy
        boxes.append((k, c['layer'], cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2))
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            if a[1] != b[1]:
                continue
            ox = min(a[3], b[3]) - max(a[2], b[2])
            oy = min(a[5], b[5]) - max(a[4], b[4])
            if ox > 0.01 and oy > 0.01:
                bad.append((a[0], b[0], round(ox, 1), round(oy, 1)))
    for k, l, x0, x1, y0, y1 in boxes:
        if (x0 < BOARD['minX'] or x1 > BOARD['maxX']
                or y0 < BOARD['minY'] or y1 > BOARD['maxY']):
            outside.append((k, round(x0, 1), round(x1, 1), round(y0, 1), round(y1, 1)))
    # 2) 焊盘（轴对齐矩形，含 TH 与背面 SMD）
    pads = []
    for k, c in comps.items():
        dx = dy = 0.0
        if k in plan['chips']:
            dx, dy = plan['chips'][k]['dx'], plan['chips'][k]['dy']
        elif k in plan['passives']:
            dx, dy = plan['passives'][k]['dx'], plan['passives'][k]['dy']
        for p in (c.get('pads') or []):
            ex, ey = pad_wh(p)
            pads.append((k, p['x'] + dx, p['y'] + dy, ex, ey, p['padNumber']))
    for i in range(len(pads)):
        da, xa, ya, wa, ha, na = pads[i]
        for j in range(i + 1, len(pads)):
            db, xb, yb, wb, hb, nb = pads[j]
            if da == db:
                continue
            if abs(xa - xb) > 260 or abs(ya - yb) > 260:
                continue
            gap = rect_sep(xa, ya, wa, ha, xb, yb, wb, hb)
            if gap < 7.0:
                worst.append((round(gap, 2), da, na, db, nb,
                              round(xa, 1), round(ya, 1)))
    worst.sort()
    print(f'== {name}: bodyOverlap={len(bad)} outside={len(outside)} padPairs<7mil={len(worst)}')
    for b in bad[:8]:
        print('   BODY', b)
    for o in outside[:8]:
        print('   OUT', o)
    for w in worst[:8]:
        print('   PAD', w)
    return not bad and not outside and not worst


def main():
    ok = True
    for name in ('PCB88', 'PCB107', 'PCB28'):
        print(f'--- {name} ---')
        plan, d, comps = build(name)
        json.dump(plan, open(os.path.join(HERE, f'plan_final_{name}.json'), 'w',
                             encoding='utf-8'), ensure_ascii=False, indent=1)
        if not validate(name, plan, d, comps):
            ok = False
    print('\nALL VALID' if ok else '\nVALIDATION FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
