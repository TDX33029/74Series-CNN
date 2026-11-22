#!/usr/bin/env python3
"""B01 y-axis body-overlap analysis (pure offline, read-only on source data).

Uses footprint-derived ROTATED body rectangles (rot=90 => length L along y,
width W along x) -- NOT the silkscreen bbox. Also computes real pad-edge gaps
between vertically adjacent chips (axis-aligned pad rectangles).
"""
import json, re, math, sys

AFTER = len(sys.argv) > 1 and sys.argv[1] == '--after'
BASE = 'tools/B01_yfix/sim_dump.json' if AFTER else 'tools/route_b01/B01_before_route.json'
LAYOUT = 'tools/B01_yfix/layout.json'


def fp_lw(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1)) * 1000 / 25.4, float(m.group(2)) * 1000 / 25.4) if m else (None, None)


def body(c):
    L, W = fp_lw(c.get('fp'))
    rot = abs(c.get('rot', 0)) % 180
    w, h = (W, L) if rot == 90 else (L, W)
    return w, h


def pad_rect(p):
    sh = p['pad']
    w, h = float(sh[1]), float(sh[2])
    rot = float(p.get('rot', p.get('rotation', 0))) % 180
    if abs(rot - 90) < 45:
        w, h = h, w
    return w / 2.0, h / 2.0


def pad_gap(ca, cb):
    """Minimum real edge gap over all pad pairs of two components (different nets)."""
    best = None
    bestpair = None
    for pa in ca.get('pins', []):
        ha, ka = pad_rect(pa)
        for pb in cb.get('pins', []):
            hb, kb = pad_rect(pb)
            if pa.get('net') and pb.get('net') and pa['net'] == pb['net']:
                continue
            dxo = max(0.0, abs(float(pa['x']) - float(pb['x'])) - (ha + hb))
            dyo = max(0.0, abs(float(pa['y']) - float(pb['y'])) - (ka + kb))
            g = math.hypot(dxo, dyo)
            if best is None or g < best:
                best, bestpair = g, (pa.get('n'), pb.get('n'), pa.get('net'), pb.get('net'))
    return best, bestpair


def main():
    d = json.load(open(BASE, encoding='utf-8'))
    us = [c for c in d['comps'] if c['des'].startswith('U')]

    cols = {}
    for c in us:
        cols.setdefault(round(c['x']), []).append(c)
    print('=== COLUMNS / VERTICAL CHAIN (rotated true body) ===')
    min_body, min_pad = 1e9, 1e9
    for x in sorted(cols):
        arr = sorted(cols[x], key=lambda c: -c['y'])
        print(f'\nCOLUMN x={x} ({len(arr)} chips): ' + ' > '.join(
            f"{c['des']}@{c['y']:.2f}" for c in arr))
        for k in range(len(arr) - 1):
            up, lo = arr[k], arr[k + 1]
            _, hu = body(up); _, hl = body(lo)
            gap = (up['y'] - hu / 2) - (lo['y'] + hl / 2)
            pg, pp = pad_gap(up, lo)
            min_body = min(min_body, gap); min_pad = min(min_pad, pg)
            print(f'  {up["des"]}<->{lo["des"]}: bodygap={gap:7.2f} mil  '
                  f'padgap={pg:7.2f} mil  minpad_pair={pp}  ctrdist={up["y"]-lo["y"]:.2f}')
    print(f'\nMIN body gap = {min_body:.2f} mil ; MIN vertical pad gap = {min_pad:.2f} mil')

    print('\n=== BOARD BOUNDARY (pad edge, EDGE=11.8) ===')
    Y0 = -3228.3465; X1 = 3937.0079
    worst = None
    for c in us:
        for p in c.get('pins', []):
            ha, ka = pad_rect(p)
            px, py = float(p['x']), float(p['y'])
            m = min(px - ha - 0.0, X1 - (px + ha), 0.0 - (py + ka), (py - ka) - Y0)
            if worst is None or m < worst[0]:
                worst = (m, c['des'], p.get('n'), px, py)
    print(f'  tightest pad-to-outline margin = {worst[0]:.2f} mil '
          f'({worst[1]}_pin{worst[2]} at {worst[3]:.1f},{worst[4]:.1f})')

    print('\n=== FIXED OBJECTS (J / LED / Q / R / RP / outline) ===')
    d0 = json.load(open('tools/route_b01/B01_before_route.json', encoding='utf-8'))
    fixed0 = {c['des']: (c['x'], c['y'], c['rot'], c['layer']) for c in d0['comps']
              if not c['des'].startswith('U')}
    fixed1 = {c['des']: (c['x'], c['y'], c['rot'], c['layer']) for c in d['comps']
              if not c['des'].startswith('U')}
    diff = [k for k in fixed0 if fixed0[k] != fixed1.get(k)]
    print(f'  fixed objects: {len(fixed0)} ; changed: {len(diff)} -> {diff}')
    print(f'  outline identical: {d0["outline"] == d["outline"]}')


if __name__ == '__main__':
    main()
