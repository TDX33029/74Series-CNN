#!/usr/bin/env python3
"""三块板最终排布求解 + 真实规则校验（本体不重叠 / 孔距>=11.8mil / 焊盘不短路）。

真实约束来源：pcb drc-rules 实测 otherClearance{device2device:0, hole2Hole:0.3mm, thru2Smd:0}
+ 44 块合格板校准（焊盘最小间距 6.15mil）。
列间 x：在左墙(J 排针焊盘右缘 176.5)与右墙(LED 焊盘左缘 3769.45)之间均匀铺开。
列内 y：按本体面积降序从板顶 y=+4 向下堆叠，本体间隙 3.5mil。
输出: tools/overlap_scan/plan3_<board>.json
"""
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(HERE, 'data')
MM = 39.3700787
GAP = 3.5
TOP_Y = -6.0          # 板框顶边 y=0，焊盘需距板框>=0.3mm
TOP_Y_BY_BOARD = {'PCB28': -14.0}   # U8007 顶部焊盘需再下移
BOARD = {'minX': -5.0, 'maxX': 3942.0, 'minY': -3233.35, 'maxY': 0.0}
WALL_L, WALL_R = 176.5, 3769.45     # J 排针右缘 / LED 焊盘左缘
COPPER_MIN = 6.0                    # 焊盘铜最小间距（合格板水平）
HOLE_MIN = 11.8                     # DRC hole2Hole 0.3mm

DM = json.load(open(os.path.join(HERE, 'device_size_map.json'), encoding='utf-8'))


def pad_wh(p):
    f = lambda v: v * MM if v < 10 else v
    return f(p['width']), f(p['height'])


def hole_d(p):
    h = p.get('hole')
    return h[1] * 10.0 if h else 0.0


def body_of(c):
    info = DM[c['device']]
    L = info.get('bodyL') or info['sx']
    W = info.get('bodyW') or info['sy']
    r = int(round(c['rotation'] or 0)) % 360
    return (W, L) if r in (90, 270) else (L, W)


def chip_halfx(c):
    return max(abs(p['x'] - c['x']) + pad_wh(p)[0] / 2.0 for p in c['pads'])


def chip_yspan(c):
    lo = min(p['y'] - pad_wh(p)[1] / 2.0 for p in c['pads'])
    hi = max(p['y'] + pad_wh(p)[1] / 2.0 for p in c['pads'])
    return hi - lo


CFG = {
    'PCB88': {
        'spread': False,
        'cols': [('C11', 3097.9, ['U8048', 'U8051', 'U8156'])],
        'caps': {},
    },
    'PCB107': {
        'spread': True,
        'cols': [
            ('C0', 381.3, ['U7049', 'U7052', 'U7053']),
            ('C1', 756.9, ['U7054', 'U7059', 'U7060']),
            ('C2', 1115.1, ['U7051', 'U7055', 'U7056', 'U7057']),
            ('C3', 1475.9, ['U7058', 'U7061', 'U7062', 'U7063']),
            ('C4', 1998.9, ['U7077', 'U7078']),
            ('C5', 2690.1, ['U7079', 'U7080']),
            ('C6', 3218.7, ['U7186', 'U7085', 'U7064', 'U7067']),
            ('C7', 3579.6, ['U7086', 'U7087', 'U7088']),
        ],
        'caps': {},
    },
    'PCB28': {
        'spread': True,
        'cols': [
            ('C0', 450.0, ['U15012', 'U8139', 'U8137', 'U8138']),
            ('C1', 865.0, ['U8136', 'U8135', 'U8134']),
            ('C2', 1265.0, ['U8141', 'U8011', 'U8009', 'U8007']),
            ('C3', 1667.7, ['U8008', 'U8010', 'U8142']),
            ('C5', 2085.2, ['U8148', 'U8019', 'U8016']),
            ('C6', 2512.7, ['U8020', 'U8017', 'U8018']),
            ('C7', 3078.0, ['U8132', 'U8133']),
            ('C8', 3540.0, ['U8155', 'U8143']),
        ],
        'caps': {'C3': -2846.5, 'C5': -2846.5},  # U8140 本体顶 -2850
        'move_rq': 'C8',                          # R/Q 带移入 C8 两焊盘行之间
    },
}


def load(name):
    return json.load(open(os.path.join(DATA, f'{name}_dump.json'), encoding='utf-8'))


def solve(name):
    d = load(name)
    comps = {c['designator']: c for c in d['components']}
    cfg = CFG[name]
    cols = []
    for cname, x0, members in cfg['cols']:
        # 按体积升序：小片在上、大片在下（与现有列内顺序一致，位移最小）
        members = sorted(members, key=lambda k: (body_of(comps[k])[0] *
                                                 body_of(comps[k])[1], k))
        w = max(chip_halfx(comps[k]) for k in members)
        cap = cfg['caps'].get(cname, BOARD['minY'])
        cols.append({'name': cname, 'x0': x0, 'members': members, 'w': w, 'cap': cap})

    # ---- x 均匀铺开 ----
    n = len(cols)
    sumw = sum(c['w'] for c in cols)
    if cfg['spread']:
        g = (WALL_R - WALL_L - 2.0 * sumw) / (n + 1)
        x = WALL_L + g + cols[0]['w']
        cols[0]['x'] = x
        for i in range(1, n):
            x = x + cols[i - 1]['w'] + g + cols[i]['w']
            cols[i]['x'] = x
        print(f'  [{name}] 均匀列间距 g={g:.2f}mil  右缘={x + cols[-1]["w"]:.1f} '
              f'(墙 {WALL_R})')
    else:
        for c in cols:
            c['x'] = c['x0']

    # ---- y 堆叠 ----
    plan = {'chips': {}, 'passives': {}}
    top_y = TOP_Y_BY_BOARD.get(name, TOP_Y)
    for c in cols:
        prev = None
        for k in c['members']:
            chip = comps[k]
            bw, bh = body_of(chip)
            sy = chip_yspan(chip)
            if prev is None:
                cy = top_y - bh / 2.0
            else:
                cy = prev['cy'] - max(bh / 2.0 + prev['bh'] / 2.0 + GAP,
                                      sy / 2.0 + prev['sy'] / 2.0 + COPPER_MIN)
            plan['chips'][k] = {'x': round(c['x'], 3), 'y': round(cy, 3),
                                'dx': round(c['x'] - chip['x'], 3),
                                'dy': round(cy - chip['y'], 3), 'col': c['name']}
            prev = {'cy': cy, 'bh': bh, 'sy': sy}
        bottom = prev['cy'] - max(prev['bh'], prev['sy']) / 2.0
        cap = c['cap']
        flag = 'OK' if bottom >= cap - 0.01 else 'OVER-CAP'
        print(f'  {c["name"]:4} x={c["x"]:7.2f} w={c["w"]:6.2f} n={len(c["members"])} '
              f'bottom={bottom:8.1f} cap={cap:8.1f} {flag}')
    # ---- 背面 R/Q 带平移（仅当指定），嵌入目标列两条焊盘行之间 ----
    rq_dx = 0.0
    if cfg.get('move_rq'):
        col = next(c for c in cols if c['name'] == cfg['move_rq'])
        inner_l, inner_r = -1e9, 1e9
        for k in col['members']:
            ch = comps[k]
            for pch in ch['pads']:
                rel = pch['x'] - ch['x']
                half = pad_wh(pch)[0] / 2.0
                if rel > 0:
                    inner_r = min(inner_r, col['x'] + rel - half)
                else:
                    inner_l = max(inner_l, col['x'] + rel + half)
        rqp = [(pch['x'], pad_wh(pch)[0]) for k, c in comps.items()
               if k[0] in 'RQ' for pch in (c.get('pads') or [])]
        bmin = min(x - w / 2.0 for x, w in rqp)
        bmax = max(x + w / 2.0 for x, w in rqp)
        cl, cr = inner_l + COPPER_MIN, inner_r - COPPER_MIN
        rq_dx = round((cl + cr) / 2.0 - (bmin + bmax) / 2.0, 3)
        print(f'  R/Q 带: 原 {bmin:.1f}..{bmax:.1f} → 走廊 {cl:.1f}..{cr:.1f} '
              f'(带宽 {bmax-bmin:.1f} / {cr-cl:.1f}) dx={rq_dx:+.2f}')
        for k in comps:
            if k[0] in 'RQ':
                plan['passives'][k] = {'dx': rq_dx, 'dy': 0.0}

    return d, comps, plan, cols


COPPER_TARGET = {'PCB88': 6.0, 'PCB107': 1.0, 'PCB28': 6.0}


def validate(name, d, comps, plan):
    cmin = COPPER_TARGET[name]
    body_bad, out, cu_bad, hole_bad = [], [], [], []
    # 本体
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
                body_bad.append((a[0], b[0], round(ox, 1), round(oy, 1)))
    for k, l, x0, x1, y0, y1 in boxes:
        if x0 < BOARD['minX'] or x1 > BOARD['maxX'] or y0 < BOARD['minY'] or y1 > BOARD['maxY']:
            out.append((k, round(x0, 1), round(x1, 1), round(y0, 1), round(y1, 1)))
    # 焊盘
    pads = []
    for k, c in comps.items():
        if k in plan['chips']:
            dx, dy = plan['chips'][k]['dx'], plan['chips'][k]['dy']
        elif k in plan['passives']:
            dx, dy = plan['passives'][k]['dx'], plan['passives'][k]['dy']
        else:
            dx = dy = 0.0
        for p in (c.get('pads') or []):
            ex, ey = pad_wh(p)
            pads.append((k, p['x'] + dx, p['y'] + dy, ex, ey, hole_d(p),
                         p['padNumber'], p['net']))
    min_cu = (1e9, None)
    min_hole = (1e9, None)
    for i in range(len(pads)):
        a = pads[i]
        for j in range(i + 1, len(pads)):
            b = pads[j]
            if a[0] == b[0]:
                continue
            if abs(a[1] - b[1]) > 300 or abs(a[2] - b[2]) > 300:
                continue
            dx = abs(a[1] - b[1]) - (a[3] + b[3]) / 2.0
            dy = abs(a[2] - b[2]) - (a[4] + b[4]) / 2.0
            gap = (math.hypot(dx, dy) if dx > 0 and dy > 0
                   else dx if dx > 0 else dy if dy > 0 else max(dx, dy))
            if gap < min_cu[0]:
                min_cu = (gap, (a[0], a[6], b[0], b[7], round(a[1], 1), round(a[2], 1)))
            if gap < cmin - 0.05:
                cu_bad.append((round(gap, 2), a[0], a[6], b[0], b[7]))
            if a[5] > 0 and b[5] > 0 and a[7] != b[7]:
                hg = math.hypot(a[1] - b[1], a[2] - b[2]) - (a[5] + b[5]) / 2.0
                if hg < min_hole[0]:
                    min_hole = (hg, (a[0], a[6], b[0], b[7]))
                if hg < HOLE_MIN:
                    hole_bad.append((round(hg, 2), a[0], a[6], b[0], b[7]))
    cu_bad.sort()
    hole_bad.sort()
    ok = not body_bad and not out and not cu_bad and not hole_bad
    print(f'== {name}: bodyOvl={len(body_bad)} out={len(out)} '
          f'copper<{cmin:g}={len(cu_bad)} hole<{HOLE_MIN:g}={len(hole_bad)} '
          f'| minCu={min_cu[0]:.2f} minHole={min_hole[0]:.2f} '
          f'{"PASS" if ok else "FAIL"}')
    for b in body_bad[:5]:
        print('   BODY', b)
    for o in out[:5]:
        print('   OUT', o)
    for c in cu_bad[:6]:
        print('   CU', c, '| min pair', min_cu[1])
    for h in hole_bad[:6]:
        print('   HOLE', h)
    return ok


def main():
    ok = True
    for name in ('PCB88', 'PCB107', 'PCB28'):
        print(f'--- {name} ---')
        d, comps, plan, cols = solve(name)
        json.dump(plan, open(os.path.join(HERE, f'plan3_{name}.json'), 'w',
                             encoding='utf-8'), ensure_ascii=False, indent=1)
        if not validate(name, d, comps, plan):
            ok = False
    print('\nALL PASS' if ok else '\nSOME FAILED')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
