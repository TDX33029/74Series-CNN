#!/usr/bin/env python3
"""Analyse connector J20802 escape slots (pure offline).

For every gap between vertically adjacent connector pads and every copper layer,
test whether a 10 mil track can run horizontally from the pad column out to
x = X_EXIT without violating clearance against pads / existing copper.
Also test the short vertical stub from each pad centre to the gap.

Usage: python -I tools/routing_batch/_b092/conn_slots.py <board.json> [x_exit]
"""
import json
import math
import sys
from collections import defaultdict

TRACK_R = 5.0
CLR_PAD = 6.0
CLR_TRK = 6.0
VIA_R = 12.01
LAYERS = [1, 2, 15, 16, 17, 18]


def mmnorm(v):
    v = float(v)
    return v * 1000.0 / 25.4 if abs(v) < 10 else v


def load(board):
    dump = json.load(open(board, encoding='utf-8'))
    pads = []
    for c in dump['components']:
        for p in c.get('pads', []):
            sh = p.get('shape') or []
            if len(sh) < 3:
                continue
            pl = p.get('layer')
            if pl == 12 or p.get('hole'):
                ls = list(range(6))
            elif pl in LAYERS:
                ls = [LAYERS.index(pl)]
            elif pl == 2:
                ls = [1]
            elif pl == 1:
                ls = [0]
            else:
                ls = list(range(6))
            pads.append(dict(des=c.get('designator'), pin=p.get('padNumber'),
                             net=(p.get('net') or '').strip(), x=p['x'], y=p['y'],
                             kind=sh[0], w=mmnorm(sh[1]), h=mmnorm(sh[2]),
                             rot=float(p.get('rotation') or 0), layers=ls))
    trk = []
    for ln in dump['copper']['lines']:
        if ln['layer'] not in LAYERS:
            continue
        trk.append(((ln.get('net') or '').strip(), LAYERS.index(ln['layer']),
                    ln['startX'], ln['startY'], ln['endX'], ln['endY']))
    vias = [((v.get('net') or '').strip(), v['x'], v['y']) for v in dump['copper']['vias']]
    return dump, pads, trk, vias


def dist_pad(px, py, p):
    dx, dy = px - p['x'], py - p['y']
    if p['rot']:
        a = math.radians(-p['rot'])
        c, s = math.cos(a), math.sin(a)
        lx = dx * c - dy * s
        ly = dx * s + dy * c
    else:
        lx, ly = dx, dy
    w, h = p['w'], p['h']
    if p['kind'] == 'RECT':
        qx = abs(lx) - w / 2.0
        qy = abs(ly) - h / 2.0
        if qx <= 0 and qy <= 0:
            return max(qx, qy)
        return math.hypot(max(qx, 0.0), max(qy, 0.0))
    if p['kind'] in ('OVAL', 'ELLIPSE'):
        if w >= h:
            a = (w - h) / 2.0
            t = max(-a, min(a, lx))
            return math.hypot(lx - t, ly) - h / 2.0
        a = (h - w) / 2.0
        t = max(-a, min(a, ly))
        return math.hypot(lx, ly - t) - w / 2.0
    return math.hypot(lx, ly) - max(w, h) / 2.0


def pt_seg(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 <= 1e-9:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def seg_clear(x1, y1, x2, y2, layer, pads, trk, vias, skip_net):
    """True if a track along this segment keeps clearance (exact sampling)."""
    L = math.hypot(x2 - x1, y2 - y1)
    n = max(2, int(L / 1.0) + 1)
    xs = [x1 + (x2 - x1) * i / (n - 1) for i in range(n)]
    ys = [y1 + (y2 - y1) * i / (n - 1) for i in range(n)]
    for p in pads:
        if p['net'] == skip_net or layer not in p['layers']:
            continue
        for x, y in zip(xs, ys):
            if dist_pad(x, y, p) < TRACK_R + CLR_PAD - 1e-6:
                return False, 'pad %s.%s(%s)' % (p['des'], p['pin'], p['net'])
    for (nnet, nl, a1, b1, a2, b2) in trk:
        if nnet == skip_net or nl != layer:
            continue
        # bbox reject
        if (max(x1, x2) < min(a1, a2) - 40 or min(x1, x2) > max(a1, a2) + 40 or
                max(y1, y2) < min(b1, b2) - 40 or min(y1, y2) > max(b1, b2) + 40):
            continue
        for x, y in zip(xs, ys):
            if pt_seg(x, y, a1, b1, a2, b2) < 2 * TRACK_R + CLR_TRK - 1e-6:
                return False, 'trk %s' % nnet
    for (vnet, vx, vy) in vias:
        if vnet == skip_net:
            continue
        for x, y in zip(xs, ys):
            if math.hypot(x - vx, y - vy) < TRACK_R + VIA_R + CLR_PAD - 1e-6:
                return False, 'via %s' % vnet
    return True, ''


def main():
    board = sys.argv[1]
    x_exit = float(sys.argv[2]) if len(sys.argv) > 2 else 360.0
    dump, pads, trk, vias = load(board)
    jp = [p for p in pads if p['des'] == 'J20802']
    jp.sort(key=lambda p: -p['y'])
    ys = sorted({round(p['y'], 2) for p in jp})
    print('J20802 pins=%d rows=%d y %.1f..%.1f' % (len(jp), len(ys), min(ys), max(ys)))
    xcols = sorted({p['x'] for p in jp})
    print('columns', xcols)
    gaps = []
    for i in range(len(ys) - 1):
        gaps.append((ys[i] + ys[i + 1]) / 2.0)
    gaps.append(ys[0] + 50.0)          # above top pad
    gaps.append(ys[-1] - 50.0)         # below bottom pad
    print('gaps', len(gaps))
    brief = json.load(open('tools/routing_batch/deepseek_targets/B09-2_FC2_brief.json',
                           encoding='utf-8'))
    residual = set(brief['current_residual_nets'])
    # which pins are residual
    res_pins = [p for p in jp if p['net'] in residual]
    print('residual connector pins: %d' % len(res_pins))

    # candidate slots: (gap, layer) lane clear from x=20..x_exit
    slots = defaultdict(list)
    for gi, gy in enumerate(gaps):
        for L in range(6):
            ok, why = seg_clear(20.0, gy, x_exit, gy, L, pads, trk, vias, skip_net=None)
            if ok:
                slots[gi].append(L)
    print('\nfree lane slots per gap:')
    for gi, gy in enumerate(gaps):
        print('  gap %2d y=%8.2f  layers=%s' % (gi, gy, slots[gi]))

    # per residual pin: which slots it can use (stub + lane)
    print('\nper residual pin candidate slots:')
    total = 0
    no_cand = []
    for p in res_pins:
        cands = []
        # nearest two gaps
        gidxs = sorted(range(len(gaps)), key=lambda g: abs(gaps[g] - p['y']))[:2]
        for gi in gidxs:
            gy = gaps[gi]
            for L in slots[gi]:
                ok1, w1 = seg_clear(p['x'], p['y'], p['x'], gy, L, pads, trk, vias,
                                    skip_net=p['net'])
                if not ok1:
                    continue
                ok2, w2 = seg_clear(p['x'], gy, x_exit, gy, L, pads, trk, vias,
                                    skip_net=p['net'])
                if not ok2:
                    continue
                cands.append((gi, L, gy))
        p['cands'] = cands
        total += len(cands)
        print('  pin %-3s %-30s y=%8.1f x=%.0f -> %d cands %s' % (
            p['pin'], p['net'].split('/')[-1], p['y'], p['x'], len(cands),
            [(c[0], c[1]) for c in cands[:8]]))
        if not cands:
            no_cand.append(p)
    print('\ntotal candidates %d for %d pins; pins with none: %d' % (
        total, len(res_pins), len(no_cand)))
    for p in no_cand:
        print('  NONE pin %s %s y=%.1f x=%.0f' % (p['pin'], p['net'], p['y'], p['x']))


if __name__ == '__main__':
    main()
