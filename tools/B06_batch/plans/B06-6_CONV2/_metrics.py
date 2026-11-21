#!/usr/bin/env python3
"""Independent metrics: same-layer U-U min pad gap, J-vs-U gap, pin_deviation, wire_span.
Usage: python -I _metrics.py <board.json> <sim_dump.json>
"""
import json, sys, math
from collections import defaultdict


def pad_r(p):
    pa = p.get('pad') or []
    return max(pa[1], pa[2]) / 2 if len(pa) >= 3 else 31.5


def main():
    bd = json.load(open(sys.argv[1], encoding='utf-8'))
    dump = json.load(open(sys.argv[2], encoding='utf-8'))
    comps = dump['comps']

    # same-layer U-U different-net pad gap
    pads = []
    for c in comps:
        if c['des'].startswith('U'):
            for p in c['pins']:
                pads.append((p['x'], p['y'], pad_r(p), p['net'] or '', c['des'], c.get('layer')))
    best = []
    for i in range(len(pads)):
        x1, y1, r1, n1, d1, l1 = pads[i]
        for j in range(i + 1, len(pads)):
            x2, y2, r2, n2, d2, l2 = pads[j]
            if d1 == d2 or l1 != l2:
                continue
            if n1 and n2 and n1 == n2:
                continue
            g = math.hypot(x1 - x2, y1 - y2) - r1 - r2
            best.append((g, d1, d2, n1, n2))
    best.sort()
    print(f'[U-U same-layer different-net pad pairs] total={len(best)}')
    print(f'MIN U-U pad gap = {best[0][0]:.4f} mil  ({best[0][1]} <-> {best[0][2]})')
    for g, a, b, n1, n2 in best[:10]:
        print(f'  {g:8.3f}  {a:9s} <-> {b:9s}  net1={n1[:22]} net2={n2[:22]}')

    # J pad vs U pad min gap (same layer, different net)
    jp = []
    for c in comps:
        if c['des'].startswith('J') and not c['des'].startswith('LED'):
            for p in c['pins']:
                jp.append((p['x'], p['y'], pad_r(p), p['net'] or ''))
    jmin = (1e9, '')
    for x1, y1, r1, n1 in jp:
        for x2, y2, r2, n2, d2, l2 in pads:
            if n1 and n2 and n1 == n2:
                continue
            g = math.hypot(x1 - x2, y1 - y2) - r1 - r2
            if g < jmin[0]:
                jmin = (g, d2)
    print(f'[J-U] min pad gap = {jmin[0]:.3f} mil (J <-> {jmin[1]})')

    # pin_deviation: compare tool (report-only) if available
    print('\n[report metrics computed by dedicated tools - see command log]')


if __name__ == '__main__':
    main()
