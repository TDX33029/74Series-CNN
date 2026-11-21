#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B08-3 离线几何计算库：焊盘坐标(rot=90)/真实焊盘净距/本体长度/排针理想y。纯离线。"""
import json, re, math, collections

BOARD = 'tools/B08_batch/data/B08-3_FC1_board.json'
b = json.load(open(BOARD, encoding='utf-8'))
CS = {c['des']: c for c in b['comps']}
SKIP = {'GND', 'VCC', '+5V', '+VLED', 'VLED', '+3V3', ''}

def fpL(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return float(m.group(1)) * 1000 / 25.4 if m else 0.0

def fpW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return float(m.group(2)) * 1000 / 25.4 if m else 0.0

L = {d: fpL(c['fp']) for d, c in CS.items()}
W = {d: fpW(c['fp']) for d, c in CS.items()}

def rot90_offset(ox, oy):
    """make_layout_dump: rotate(ox,oy,-delta), delta=90 -> (-oy, ox)"""
    return (-oy, ox)

def pad_r(p):
    pa = p.get('pad') or []
    return max(pa[1], pa[2]) / 2 if len(pa) >= 3 else 31.5

def u_pads(des, x, y, rot=90):
    """返回该U旋转后所有焊盘的绝对坐标与半径/net。"""
    c = CS[des]
    out = []
    delta = rot - float(c.get('rot', 0))
    for p in c['pins']:
        ox, oy = p['x'] - c['x'], p['y'] - c['y']
        if abs(delta) > 0.01:
            rx, ry = rot90_offset(ox, oy)
        else:
            rx, ry = ox, oy
        out.append((x + rx, y + ry, pad_r(p), p.get('net') or ''))
    return out

def min_pad_gap(layout_u, verbose_pairs=0):
    """layout_u: {des:(x,y,rot)}; 返回同层不同net焊盘最小净距及最差对。"""
    pads = []
    for des, (x, y, rot) in layout_u.items():
        for (px, py, r, net) in u_pads(des, x, y, rot):
            pads.append((px, py, r, net, des))
    best = (1e18, None, None)
    pairs = []
    for i in range(len(pads)):
        x1, y1, r1, n1, d1 = pads[i]
        for j in range(i + 1, len(pads)):
            x2, y2, r2, n2, d2 = pads[j]
            if d1 == d2:
                continue
            if n1 and n2 and n1 == n2:
                continue
            g = math.hypot(x1 - x2, y1 - y2) - r1 - r2
            pairs.append((g, d1, d2, round(x1, 1), round(y1, 1), round(x2, 1), round(y2, 1), n1, n2))
            if g < best[0]:
                best = (g, d1, d2)
    pairs.sort()
    return best, pairs

def ideal_y():
    j = next(c for c in b['comps'] if c['des'].startswith('J'))
    net_y = collections.defaultdict(list)
    for p in j['pins']:
        if p['net'] and p['net'] not in SKIP:
            net_y[p['net']].append(p['y'])
    net_y = {n: sum(v) / len(v) for n, v in net_y.items()}
    ideal = {}
    for c in b['comps']:
        if not c['des'].startswith('U'):
            continue
        jn = set(p['net'] for p in c['pins'] if p['net'] in net_y)
        ideal[c['des']] = sum(net_y[n] for n in jn) / len(jn) if jn else None
    return ideal

if __name__ == '__main__':
    v1 = json.load(open('tools/B08_batch/plans/B08-3_FC1/layout.json', encoding='utf-8'))
    ul = {d: (v['x'], v['y'], v['rot']) for d, v in v1.items() if d.startswith('U')}
    best, pairs = min_pad_gap(ul)
    print('v1 min gap = %.3f  %s <-> %s' % best)
    print('worst 12 pairs:')
    for g, a, bb, x1, y1, x2, y2, n1, n2 in pairs[:12]:
        print('  %6.2f  %s(%6.1f,%8.1f)[%s] <-> %s(%6.1f,%8.1f)[%s]' %
              (g, a, x1, y1, n1[:14], bb, x2, y2, n2[:14]))
    print('\nideal y:')
    for d, v in sorted(ideal_y().items(), key=lambda kv: -(kv[1] if kv[1] is not None else -99999)):
        print('  %-7s ideal=%s L=%.1f' % (d, ('%.1f' % v) if v is not None else 'None', L[d]))
