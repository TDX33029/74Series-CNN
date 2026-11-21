#!/usr/bin/env python3
"""B06 系列离线规划 v5：两阶段装箱→列内自适应间距→焊盘级反馈环→plan.json。

用法: python tools/plan_work/build_b06x.py <BOARD> [<BOARD> ...]
"""
import json
import math
import itertools
import sys

PWR = {'GND', 'VCC', '+5V', '+VLED', '+3V3'}
Y_TOP, Y_BOT = -12.0, -3216.0
WINDOW = Y_TOP - Y_BOT
LED_X = 3845.5
BAND_SLOTS = [575.0, 1356.0, 2137.0, 2918.0]
BAND_Y0 = -3012.0
MARGIN = 5.0
MIN_EDGE = 6.5


def rot_xy(dx, dy, deg):
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return (dx * c + dy * s, -dx * s + dy * c)


def pad_bbox(w, h, deg):
    d = abs(((deg % 180) + 180) % 180)
    return (w, h) if (d < 45 or d > 135) else (h, w)


class Board:
    def __init__(self, board):
        self.board = board
        try:
            self.uuid = {'B06-1_CONV2': '1065a48992fe514e', 'B06-2_CONV2': 'b4821cc3c9ac1c41'}[board]
        except KeyError:
            q = json.load(open('BOARD_PROCESS_ORDER.json', encoding='utf-8'))
            self.uuid = next(i['pcb'] for i in q['queue'] if i['board'] == board)
        bd = json.load(open(f'tools/plan_work/data/{board}_board.json', encoding='utf-8'))
        self.comps = {c['des']: c for c in bd['comps']}
        self.ALL = list(self.comps)
        self.J = [d for d in self.ALL if d.startswith('J')]
        self.U = [d for d in self.ALL if d.startswith('U')]
        self.LED = [d for d in self.ALL if d.startswith('LED')]
        self.Q = [d for d in self.ALL if d.startswith('Q')]
        self.R = [d for d in self.ALL if d.startswith('R') and not d.startswith('RP')]
        self.RP = [d for d in self.ALL if d.startswith('RP')]

    def pads(self, des):
        c = self.comps[des]
        out = []
        for p in c['pins']:
            if p.get('__err'):
                continue
            w, h = p['pad'][1], p['pad'][2]
            bw, bh = pad_bbox(w, h, p.get('rot', 0) or 0)
            out.append((p['x'] - c['x'], p['y'] - c['y'], bw / 2, bh / 2, p['net'] or ''))
        return out

    def orient(self, des, vertical=True):
        cur = self.comps[des]['rot'] or 0
        for cand in (cur, cur + 90, cur - 90, cur + 180):
            xs, ys = 0.0, 0.0
            for dx, dy, hw, hh, n in self.pads(des):
                wx, wy = rot_xy(dx, dy, cand - cur)
                xs = max(xs, abs(wx) + hw)
                ys = max(ys, abs(wy) + hh)
            if (ys >= xs) == vertical:
                return (cand % 360, xs, ys)
        return None

    def world_pads(self, des, x, y, rot):
        cur = self.comps[des]['rot'] or 0
        out = []
        for dx, dy, hw, hh, n in self.pads(des):
            wx, wy = rot_xy(dx, dy, rot - cur)
            pw, ph = pad_bbox(hw * 2, hh * 2, rot)
            out.append((x + wx, y + wy, pw / 2, ph / 2, n))
        return out


def min_edge_scan(items):
    worst = []
    for i in range(len(items)):
        d1, x1, y1, a1, b1, n1, l1 = items[i]
        for j in range(i + 1, len(items)):
            d2, x2, y2, a2, b2, n2, l2 = items[j]
            if l1 != l2 or (n1 and n1 == n2):
                continue
            dx = abs(x1 - x2) - (a1 + a2)
            dy = abs(y1 - y2) - (b1 + b2)
            sep = max(dx, dy)
            if sep < MIN_EDGE:
                worst.append((sep, d1, d2))
    worst.sort()
    return worst


def build(bd):
    U, LED, Q, R, RP = bd.U, bd.LED, bd.Q, bd.R, bd.RP
    print(f'===== {bd.board}: U={len(U)} LED={len(LED)} Q={len(Q)} R={len(R)} =====')
    VD = {d: bd.orient(d, True) for d in U}
    HD = {d: bd.orient(d, False) for d in U}

    # LED 模块匹配
    led_mod, usedQ, usedR = {}, set(), set()
    power_leds = sorted(d for d in LED if d.startswith('LEDP'))
    mod_leds = sorted(d for d in LED if d not in power_leds)
    for L in mod_leds:
        lnets = [n for _, _, _, _, n in bd.pads(L) if n]
        cands = [q for q in Q if q not in usedQ and {n for _, _, _, _, n in bd.pads(q)} & set(lnets)]
        assert cands, f'{L}: no Q'
        q = sorted(cands)[0]
        qnets = {n for _, _, _, _, n in bd.pads(q)}
        other = [n for n in lnets if n not in qnets] or lnets
        r1 = sorted([r for r in R if r not in usedR and {n for _, _, _, _, n in bd.pads(r)} & set(other)])[0]
        base = {n for n in qnets if n not in lnets and n not in PWR}
        r10 = sorted([r for r in R if r not in usedR and r != r1 and {n for _, _, _, _, n in bd.pads(r)} & base])[0]
        usedQ.add(q); usedR |= {r1, r10}
        led_mod[L] = (q, r1, r10)
    print(f'模块匹配 {len(led_mod)}/{len(mod_leds)}')

    # LED 分组/y
    CTRL_KW = ('CLK', 'RST', 'RESET', 'BUSY', 'DONE', 'READY', 'ERROR', 'REQ', 'ACK', 'EN',
               'LAST', 'ACC', 'FLAG', 'LD', 'LOAD', 'CE', 'WE', 'OE', 'NCS', 'DIR', 'READ')
    grp = {'power': power_leds, 'control': [], 'data': []}
    for L in mod_leds:
        name = L[4:]
        if name.startswith(('PSUM', 'S12', 'S13', 'DATA', 'LAT', 'ADDR', 'INA', 'IN_', 'ADD_', 'A_LAT', 'CNT', 'MC')):
            grp['data'].append(L)
        elif any(k in name for k in CTRL_KW):
            grp['control'].append(L)
        else:
            grp['data'].append(L)
    order = grp['power'] + grp['control'] + grp['data']
    led_y, y = {}, -3140.0
    for i, L in enumerate(order):
        if i and ((L in grp['control'] and order[i-1] in grp['power']) or (L in grp['data'] and order[i-1] in grp['control'])):
            y += 70
        led_y[L] = round(y, 1)
        y += 122

    # 列内自适应间隙（底部焊盘余量 slack）
    def slack(des):
        return VD[des][2] - max(abs(p[1]) + p[3] for p in bd.world_pads(des, 0, 0, VD[des][0]))

    def col_len(c):
        tot = 0.0
        for k, d in enumerate(c):
            tot += VD[d][2] * 2
            if k:
                g = max(19.0, MIN_EDGE + 2 - max(0.0, slack(c[k-1])) - max(0.0, slack(d)))
                tot += g
        return tot

    # 两阶段装箱：c1-c4 限高（横带上方），c5+ 全高
    band_yh = 189.0
    cap_shallow = -12 - (BAND_Y0 + band_yh + 6)
    cols = [[] for _ in range(7)]
    caps = [cap_shallow] * 4 + [WINDOW] * 3
    for it in sorted(U, key=lambda d: -(VD[d][2] * 2)):
        for ci in range(7):
            if col_len(cols[ci] + [it]) <= caps[ci] + 1e-6:
                cols[ci].append(it)
                break
    cols = [c for c in cols if c]
    placed = [d for c in cols for d in c]
    leftover = [d for d in U if d not in placed]
    print(f'装箱: {[len(c) for c in cols]} 余 {leftover}')

    # 信号流链排序（列间）
    Wt = {}
    for a, b in itertools.combinations(U, 2):
        na = {n for _, _, _, _, n in bd.pads(a) if n and not n.startswith('$') and n not in PWR}
        nb = {n for _, _, _, _, n in bd.pads(b) if n and not n.startswith('$') and n not in PWR}
        w = len(na & nb)
        if w:
            Wt[(a, b)] = Wt[(b, a)] = w
    if Wt:
        chain = [max(U, key=lambda d: sum(Wt.get((d, o), 0) for o in U))]
        rest = [d for d in U if d != chain[0]]
        while rest:
            best, side = None, -1
            for d in rest:
                wh, wt = Wt.get((d, chain[0]), 0), Wt.get((chain[-1], d), 0)
                if max(wh, wt) > side:
                    side, best = max(wh, wt), (d, 'L' if wh >= wt else 'R')
            d, s = best if best else (rest[0], 'R')
            (chain.insert(0, d) if s == 'L' else chain.append(d))
            rest.remove(d)
        pos = {d: i for i, d in enumerate(chain)}
        cols.sort(key=lambda c: min(pos[d] for d in c))
    ncol = len(cols)

    band = {}
    for k, d in enumerate(leftover[:len(BAND_SLOTS)]):
        band[d] = (BAND_SLOTS[k], BAND_Y0, HD[d][0], 1)
    homeless = leftover[len(BAND_SLOTS):]
    band_y = BAND_Y0
    print(f'横带: {list(band)} 无家可归: {homeless}')

    # 列内 y
    col_y = {}
    col_gap = {}
    def layout_col(c):
        yy = Y_TOP
        for k, d in enumerate(c):
            center = yy - VD[d][2]
            col_y[d] = round(center, 2)
            yy = center - VD[d][2]  # 底缘
            if k + 1 < len(c):
                nxt = c[k+1]
                g = max(19.0, col_gap.get((d, nxt), 0),
                        MIN_EDGE + 2 - max(0.0, slack(d)) - max(0.0, slack(nxt)))
                col_gap[(d, nxt)] = g
                yy -= g  # 下一片顶缘
    for c in cols:
        layout_col(c)

    # x 链 + 焊盘级反馈环
    hs = [max(VD[d][1] for d in c) for c in cols]
    def xs_of():
        xs = [182.5 + hs[0]]
        for i in range(1, len(hs)):
            xs.append(xs[-1] + hs[i-1] + hs[i] + 6 + MARGIN)
        return xs
    xs = xs_of()

    front_items = []
    for it in range(12):
        front_items = []
        for ci, c in enumerate(cols):
            for d in c:
                for p in bd.world_pads(d, xs[ci], col_y[d], VD[d][0]):
                    front_items.append((d, p[0], p[1], p[2], p[3], p[4], 1))
        for d, (bx, by, br, bl) in band.items():
            for p in bd.world_pads(d, bx, by, br):
                front_items.append((d, p[0], p[1], p[2], p[3], p[4], 1))
        worst = min_edge_scan(front_items)
        if not worst:
            break
        sep, d1, d2 = worst[0]
        _w = [(f'{a}@({round(x)},{round(y)})', f'{b}@({round(x2)},{round(y2)})') for s_, a, x, y, b, x2, y2 in []]  # noop
        _pw = {}
        for it_ in front_items:
            _pw.setdefault(it_[0], []).append((round(it_[1]), round(it_[2])))
        print(f'  最差 {sep:.1f} {d1}{_pw.get(d1, [])[:4]} vs {d2}{_pw.get(d2, [])[:4]}')
        c1i = next((i for i, c in enumerate(cols) if d1 in c), None)
        c2i = next((i for i, c in enumerate(cols) if d2 in c), None)
        if d1 in band or d2 in band:
            nb = band_y - (MIN_EDGE - sep) - 2
            if nb - 189 >= Y_BOT + 10:
                band_y = nb
                for d in band:
                    band[d] = (band[d][0], band_y, band[d][2], 1)
                print(f'  反馈: 横带下移至 {band_y} (最差 {sep:.1f} {d1}/{d2})')
                continue
            print(f'  反馈失败(横带到底): {worst[:3]}')
            break
        if c1i is not None and c2i is not None and c1i != c2i:
            lo = min(c1i, c2i)
            hs[lo] += (MIN_EDGE - sep) + 1
            xs = xs_of()
            print(f'  反馈: 加宽列{lo}右界 (最差 {sep:.1f} {d1}/{d2})')
            continue
        if c1i is not None and c1i == c2i:
            c = cols[c1i]
            for k in range(len(c) - 1):
                if {d1, d2} == {c[k], c[k+1]}:
                    col_gap[(c[k], c[k+1])] = col_gap.get((c[k], c[k+1]), 19) + (MIN_EDGE - sep) + 1
            layout_col(c)
            print(f'  反馈: 列{c1i} 内间隙加大 ({d1}/{d2})')
            continue
        print(f'  反馈无法处理: {worst[:3]}')
        break
    worst = min_edge_scan(front_items)
    print(f'反馈终态最差边距: {worst[0][0] if worst else "PASS(>=6.5)"}')

    # 背面行
    chip_center_max = max(p[1] + p[3] for p in front_items if not p[0].startswith('LED'))
    def xh(des, rot):
        cur = bd.comps[des]['rot'] or 0
        return max(abs(rot_xy(dx, dy, rot - cur)[0]) + hw for dx, dy, hw, hh, n in bd.pads(des))
    rq_hw = xh(R[0], 90) if R else 12
    r10k = round(chip_center_max + 90, 1)
    r1k = round(r10k + 2 * rq_hw + 8, 1)
    qp = [(dx, dy) for dx, dy, hw, hh, n in bd.pads(Q[0])]
    cur_q = bd.comps[Q[0]]['rot'] or 0
    led_lx = LED_X - 50
    y_rows = sorted(set(led_y[L] for L in led_mod))
    def q_ok(qc, qrot):
        qh = xh(Q[0], qrot)
        if qc - qh < r1k + rq_hw + 6:
            return False
        for yy in y_rows:
            for dx, dy in qp:
                wx, wy = rot_xy(dx, dy, qrot - cur_q)
                px, py = qc + wx, yy + wy
                if math.hypot(px - led_lx, py - yy) < 88:
                    return False
                for d2, cx, cy, a2, b2, n2, l2 in front_items:
                    if not d2.startswith('LED') and abs(cx - px) < 130 and math.hypot(cx - px, cy - py) < 88:
                        return False
        return True
    qx = qrot = None
    for cand in range(3760, 3300, -2):
        if q_ok(cand, 0):
            qx, qrot = cand, 0
            break
    if qx is None:
        for cand in range(3760, 3300, -2):
            if q_ok(cand, 90):
                qx, qrot = cand, 90
                break
    assert qx is not None, 'Q 无合法位置'
    print(f'背面行: R10k={r10k} R1k={r1k} Q={qx}(rot{qrot})')

    placements = []
    for ci, c in enumerate(cols):
        for d in c:
            placements.append({'des': d, 'x': round(xs[ci], 2), 'y': col_y[d], 'rot': VD[d][0], 'layer': 1})
    for d, (bx, by, br, bl) in band.items():
        placements.append({'des': d, 'x': bx, 'y': round(by, 2), 'rot': br, 'layer': bl})
    for L in LED:
        placements.append({'des': L, 'x': LED_X, 'y': led_y[L], 'rot': 0, 'layer': 1})
    for L, (q, r1, r10) in led_mod.items():
        yy = led_y[L]
        placements += [{'des': r10, 'x': r10k, 'y': yy, 'rot': 90, 'layer': 2},
                       {'des': r1, 'x': r1k, 'y': yy, 'rot': 90, 'layer': 2},
                       {'des': q, 'x': qx, 'y': yy, 'rot': qrot, 'layer': 2}]
    for L in power_leds:
        for rp in RP:
            placements.append({'des': rp, 'x': r1k, 'y': led_y[L], 'rot': 90, 'layer': 2})
    plan = {'board': bd.board, 'pcbUuid': bd.uuid, 'placements': placements,
            'ledGroups': grp, 'homeless': homeless,
            'notes': f'{ncol}列+横带{len(band)}；背面 R10k {r10k}/R1k {r1k}/Q {qx}(rot{qrot})'}
    json.dump(plan, open(f'tools/plan_work/{bd.board}/plan.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(f'plan.json: {len(placements)} placements, homeless={homeless}')


for name in sys.argv[1:]:
    build(Board(name))
