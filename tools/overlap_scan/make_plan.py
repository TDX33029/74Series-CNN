#!/usr/bin/env python3
"""生成三块板的芯片新坐标（按体积排序、列内重排），并离线校验。

规则:
  - 每列内按本体面积(L×W)从大到小、从板顶(y=+4)向下堆叠，本体间隙 GAP。
  - x 保持列中心不变；PCB28 允许指定换列（见 ASSIGN）。
  - LED / R / Q / J 不动。
输出: tools/overlap_scan/plan_<board>.json
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
GAP = 3.5          # 本体最小间隙
PAD_GAP = 10.5     # 同列相邻芯片焊盘最小间隙（真 DRC Clearance=0.152mm 的余量）
TOP_Y = 4.0
BOARD = {'minX': -5.0, 'maxX': 3942.0, 'minY': -3233.35, 'maxY': 5.0}


def load(name):
    return json.load(open(os.path.join(DATA, f'{name}_dump.json'), encoding='utf-8'))


def dev_map():
    return json.load(open(os.path.join(HERE, 'device_size_map.json'), encoding='utf-8'))


def body_of(c, dm):
    info = dm[c['device']]
    L = info.get('bodyL') or info['sx']
    Wd = info.get('bodyW') or info['sy']
    r = int(round(c['rotation'] or 0)) % 360
    if r in (90, 270):
        return Wd, L
    return L, Wd


# ---- 各板列定义 ----
COLS = {
    'PCB107': [381.3, 756.9, 1115.1, 1475.9, 1998.9, 2690.1, 3218.7, 3579.6],
    'PCB88': [406.0, 770.0, 847.7, 1306.2, 1356.0, 1346.0, 1750.3, 2172.0,
              2194.4, 2638.5, 2993.0, 3097.9],
    'PCB28': [450.0, 865.0, 1265.0, 1667.7, 1900.0, 2085.2, 2512.7, 3078.0],
}

# PCB28 指派（列索引 -> 器件）；其余芯片保持原列
ASSIGN = {
    'PCB28': {
        0: ['U8139', 'U15012', 'U8138', 'U8137'],
        1: ['U8135', 'U8136', 'U8134'],
        2: ['U8007', 'U8009', 'U8011', 'U8141'],
        3: ['U8148', 'U8142', 'U8017'],          # 受 U8140 限制
        4: [],                                   # U8140 横放，冻结
        5: ['U8019', 'U8016', 'U8018', 'U8143'],
        6: ['U8132', 'U8008', 'U8155'],
        7: ['U8133', 'U8010', 'U8020'],
    },
    'PCB107': {
        0: ['U7049', 'U7052', 'U7053'],
        1: ['U7054', 'U7059', 'U7060'],
        2: ['U7051', 'U7055', 'U7056', 'U7057'],
        3: ['U7058', 'U7061', 'U7062', 'U7063'],
        4: ['U7077', 'U7078'],
        5: ['U7079', 'U7080'],
        6: ['U7186', 'U7085', 'U7067', 'U7064'],
        7: ['U7086', 'U7087', 'U7088'],          # 原样保留
    },
    'PCB88': {
        11: ['U8048', 'U8051', 'U8156'],
    },
}
# 不重排的列（PCB107 COL7 / PCB88 其它列保持原坐标）
FREEZE_COLS = {'PCB107': [7], 'PCB88': list(range(0, 11)), 'PCB28': [2, 4]}


def plan_board(name):
    d = load(name)
    dm = dev_map()
    comps = {c['designator']: c for c in d['components']}
    chips = {k: v for k, v in comps.items() if k.startswith('U')}
    out = {}
    frozen = set(FREEZE_COLS.get(name, []))
    assign = ASSIGN[name]
    for ci, xs in enumerate(COLS[name]):
        if ci in frozen:
            continue
        des_list = assign.get(ci)
        if not des_list:
            # 未指定：收集当前列成员（按 x 匹配，容差 40）
            des_list = [k for k, c in chips.items()
                        if abs(c['x'] - xs) < 40 and c['rotation'] is not None
                        and int(round(c['rotation'])) % 180 == 90]
            des_list.sort()
        # 计算顺序：体积(面积)降序，稳定按位号
        items = sorted(des_list,
                       key=lambda k: (-(body_of(chips[k], dm)[0] *
                                        body_of(chips[k], dm)[1]), k))

        def span_y(k):
            c = chips[k]
            pads = c.get('pads') or []
            if not pads:
                return body_of(c, dm)[1]
            return (max(p['y'] + p['height'] / 2 for p in pads)
                    - min(p['y'] - p['height'] / 2 for p in pads))

        prev = None
        for k in items:
            c = chips[k]
            w, h = body_of(c, dm)
            sy = span_y(k)
            if prev is None:
                cy = TOP_Y - h / 2.0
            else:
                d = max(h / 2.0 + prev['h'] / 2.0 + GAP,
                        sy / 2.0 + prev['sy'] / 2.0 + PAD_GAP)
                cy = prev['cy'] - d
            out[k] = {'x': round(xs, 3), 'y': round(cy, 3),
                      'dx': round(xs - c['x'], 3),
                      'dy': round(cy - c['y'], 3),
                      'col': ci, 'bodyW': round(w, 2), 'bodyH': round(h, 2)}
            prev = {'cy': cy, 'h': h, 'sy': sy}
        if items:
            bottom = prev['cy'] - max(prev['h'], prev['sy']) / 2.0
            print(f'  {name} COL{ci} x{xs}: ' +
                  ', '.join(f'{k}' for k in items) + f'  bottom={bottom:.1f}')

    return out


def pad_r(p, ang):
    a = p['width'] / 2.0
    b = p['height'] / 2.0
    rot = math.radians(p.get('rotation') or 0)
    th = ang - rot
    ca, sa = math.cos(th), math.sin(th)
    return 1.0 / math.sqrt((ca / a) ** 2 + (sa / b) ** 2)


def validate(name, plan):
    d = load(name)
    dm = dev_map()
    comps = {c['designator']: c for c in d['components']}
    # 1) 本体重叠 + 出板
    boxes = []
    for k, c in comps.items():
        if not k.startswith('U'):
            continue
        w, h = body_of(c, dm)
        dx = plan[k]['dx'] if k in plan else 0.0
        dy = plan[k]['dy'] if k in plan else 0.0
        cx, cy = c['x'] + dx, c['y'] + dy
        boxes.append((k, c['layer'], cx - w / 2, cx + w / 2, cy - h / 2, cy + h / 2))
    bad = []
    for i in range(len(boxes)):
        for j in range(i + 1, len(boxes)):
            a, b = boxes[i], boxes[j]
            if a[1] != b[1]:
                continue
            ox = min(a[3], b[3]) - max(a[2], b[2])
            oy = min(a[5], b[5]) - max(a[4], b[4])
            if ox > 0.01 and oy > 0.01:
                bad.append((a[0], b[0], round(ox, 1), round(oy, 1)))
    outside = []
    for k, l, x0, x1, y0, y1 in boxes:
        if x0 < BOARD['minX'] or x1 > BOARD['maxX'] or y0 < BOARD['minY'] or y1 > BOARD['maxY']:
            outside.append((k, round(x0, 1), round(x1, 1), round(y0, 1), round(y1, 1)))
    # 2) 焊盘间隙（椭圆近似）
    pads = []
    for k, c in comps.items():
        dx = plan[k]['dx'] if k in plan else 0.0
        dy = plan[k]['dy'] if k in plan else 0.0
        for p in (c.get('pads') or []):
            pads.append((k, p['x'] + dx, p['y'] + dy, p['width'], p['height'],
                         p.get('rotation') or 0, p['padNumber']))
    worst = []
    n = len(pads)
    for i in range(n):
        da, xa, ya, wa, ha, ra, na = pads[i]
        for j in range(i + 1, n):
            db, xb, yb, wb, hb, rb, nb = pads[j]
            if da == db:
                continue
            if abs(xa - xb) > 200 or abs(ya - yb) > 200:
                continue
            dist = math.hypot(xa - xb, ya - yb)
            ang = math.atan2(ya - yb, xa - xb)
            pa = {'width': wa, 'height': ha, 'rotation': ra}
            pb = {'width': wb, 'height': hb, 'rotation': rb}
            gap = dist - pad_r(pa, ang) - pad_r(pb, ang + math.pi)
            if gap < 8.0:
                worst.append((round(gap, 2), da, na, db, nb))
    worst.sort()
    print(f'== {name}: bodyOverlaps={len(bad)} outside={len(outside)} '
          f'padPairs<8mil={len(worst)}')
    for b in bad[:8]:
        print('   BODY', b)
    for o in outside[:8]:
        print('   OUT', o)
    for w in worst[:8]:
        print('   PAD', w)
    return not bad and not outside


def main():
    ok = True
    for name in ('PCB88', 'PCB107', 'PCB28'):
        print(f'--- planning {name} ---')
        plan = plan_board(name)
        json.dump(plan, open(os.path.join(HERE, f'plan_{name}.json'), 'w',
                             encoding='utf-8'), ensure_ascii=False, indent=1)
        if not validate(name, plan):
            ok = False
    print('\nALL VALID' if ok else '\nVALIDATION FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
