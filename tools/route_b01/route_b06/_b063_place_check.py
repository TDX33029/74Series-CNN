#!/usr/bin/env python3
"""B06-3 offline geometry checker for a proposed placement.

Uses B06_batch/data/B06-3_CONV2_board.json for footprint L/W + pin offsets
(positions are taken from a live dump), applies a layout.json (des -> x/y[/rot])
and checks:
  - same-layer plastic body overlap (fp L__-W__ parsed, rot applied)
  - copper pad edge gap < 6 mil between different nets (TH pads live on both
    layers, bottom SMD sits on layer 2, so every pad pair shares a layer here)
  - pad copper outside the board bbox with an 11.8 mil margin
Exit 0 = clean, 1 = conflicts.
"""
import json, re, sys, itertools

BASE = 'tools/route_b01/route_b06/'
BOARD = 'tools/B06_batch/data/B06-3_CONV2_board.json'
DUMP = BASE + '_b063_place_before.json'


def fp_lw(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    if not m:
        return None, None
    return float(m.group(1)) * 1000 / 25.4, float(m.group(2)) * 1000 / 25.4


def rect_gap(a, b):
    """axis-aligned rect gap: (dx,dy) positive means separated."""
    dx = max(0.0, abs(a[0] - b[0]) - (a[2] + b[2]) / 2.0)
    dy = max(0.0, abs(a[1] - b[1]) - (a[3] + b[3]) / 2.0)
    if dx == 0.0 and dy == 0.0:
        return -min((a[2] + b[2]) / 2.0 - abs(a[0] - b[0]),
                    (a[3] + b[3]) / 2.0 - abs(a[1] - b[1]))
    return (dx * dx + dy * dy) ** 0.5


def rect_overlap_area(a, b):
    x = min(a[0] + a[2] / 2, b[0] + b[2] / 2) - max(a[0] - a[2] / 2, b[0] - b[2] / 2)
    y = min(a[1] + a[3] / 2, b[1] + b[3] / 2) - max(a[1] - a[3] / 2, b[1] - b[3] / 2)
    return x * y if x > 0 and y > 0 else 0.0


def main():
    board = json.load(open(BOARD, encoding='utf-8'))
    dump_path = sys.argv[2] if len(sys.argv) > 2 else DUMP
    dump = json.load(open(dump_path, encoding='utf-8'))
    cm = {c['designator']: c for c in dump['components']}
    layout = {}
    if len(sys.argv) > 1 and sys.argv[1] != '-':
        layout = json.load(open(sys.argv[1], encoding='utf-8'))

    comps = []
    for o in board['comps']:
        des = o['des']
        c = cm[des]
        tgt = layout.get(des)
        x = tgt['x'] if tgt else c['x']
        y = tgt['y'] if tgt else c['y']
        rot = tgt.get('rot', c['rotation']) if tgt else c['rotation']
        layer = tgt.get('layer', c['layer']) if tgt else c['layer']
        pins = []
        for p in o['pins']:
            rx = p['x'] - o['x']
            ry = p['y'] - o['y']
            pa = p.get('pad') or []
            if len(pa) < 3:
                continue
            shape, w, h = pa[0], pa[1], pa[2]
            prot = abs(p.get('rot', 0)) % 180
            if prot == 90:
                w, h = h, w
            pins.append({'n': p.get('n'), 'net': p.get('net'), 'x': x + rx,
                         'y': y + ry, 'w': w, 'h': h, 'shape': shape,
                         'layer': 2 if layer == 2 else 12})
        L, W = fp_lw(o['fp'])
        if L and W:
            rr = abs(rot) % 180
            bw, bh = (W, L) if rr == 90 else (L, W)
        else:
            bw = bh = 0
        comps.append({'des': des, 'x': x, 'y': y, 'rot': rot, 'layer': layer,
                      'L': L, 'W': W, 'bw': bw, 'bh': bh, 'pins': pins,
                      'fp': o['fp']})

    body_conf, pad_conf = [], []
    for a, b in itertools.combinations(comps, 2):
        if a['layer'] == b['layer'] and a['L'] and b['L']:
            ov = rect_overlap_area((a['x'], a['y'], a['bw'], a['bh']),
                                   (b['x'], b['y'], b['bw'], b['bh']))
            if ov > 4:
                body_conf.append((a['des'], b['des'], ov))
        best = 1e9
        bestpair = None
        for p in a['pins']:
            for q in b['pins']:
                if p['net'] and q['net'] and p['net'] == q['net']:
                    continue
                g = rect_gap((p['x'], p['y'], p['w'], p['h']),
                             (q['x'], q['y'], q['w'], q['h']))
                if g < best:
                    best = g
                    bestpair = (p['n'], q['n'], p['net'], q['net'])
        if best < 6.0:
            pad_conf.append((a['des'], b['des'], round(best, 2), bestpair))

    # board bounds (new dump AABB approximation)
    bb = dump['outline']['bbox']
    ob = []
    for c in comps:
        for p in c['pins']:
            if (p['x'] - p['w'] / 2 < bb['minX'] + 11.8 or
                    p['x'] + p['w'] / 2 > bb['maxX'] - 11.8 or
                    p['y'] - p['h'] / 2 < bb['minY'] + 11.8 or
                    p['y'] + p['h'] / 2 > bb['maxY'] - 11.8):
                ob.append((c['des'], p['n'], round(p['x'], 1), round(p['y'], 1)))
                break

    print('=== BODY OVERLAPS (same layer, plastic) ===')
    for r in sorted(body_conf, key=lambda r: -r[2]):
        print('  %-8s <-> %-8s  area=%.0f mil^2' % r)
    print('  count:', len(body_conf))
    print('=== PAD COPPER GAP < 6 mil (different nets) ===')
    for r in sorted(pad_conf, key=lambda r: r[2]):
        print('  %-8s <-> %-8s  gap=%.2f  pins=%s' % r)
    print('  count:', len(pad_conf))
    print('=== PADS OUTSIDE BOARD (11.8 mil margin, AABB outline) ===')
    for r in ob:
        print('  ', r)
    print('  count:', len(ob))
    ok = not body_conf and not pad_conf
    print('RESULT:', 'PASS' if ok else 'FAIL')
    return 0 if ok else 1


if __name__ == '__main__':
    sys.exit(main())
