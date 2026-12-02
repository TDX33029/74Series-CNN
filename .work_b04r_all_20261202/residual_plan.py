#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Emit a residual plan: only nets whose copper is not already fully in the board.

Compares a routing plan with a `pcb track-list` / `pcb via-list` dump.
Nets whose segments and vias are all present (tolerance 1 mil) are dropped so a
retry after a crash does not duplicate copper.

usage: residual_plan.py <plan> <tracks.json> <vias.json> <out.json>
"""
import json, sys
from collections import defaultdict

TOL = 1.0
LAP = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}


def load(path):
    s = open(path, encoding='utf-8').read()
    i = s.find('{')
    return json.JSONDecoder().raw_decode(s[i:])[0]


def seg_key(layer, x1, y1, x2, y2):
    # quantise + canonicalise direction
    if (x2, y2) < (x1, y1):
        x1, y1, x2, y2 = x2, y2, x1, y1
    q = lambda v: round(v / 5.0) * 5.0   # 5 mil bucket
    return (layer, q(x1), q(y1), q(x2), q(y2))


def main():
    plan = json.load(open(sys.argv[1], encoding='utf-8'))
    tr = load(sys.argv[2])['result']
    vl = load(sys.argv[3])['result']
    have_seg = defaultdict(set)
    for l in tr.get('lines', []):
        have_seg[l['net']].add(seg_key(l['layer'], l['startX'], l['startY'],
                                      l['endX'], l['endY']))
    have_via = defaultdict(list)
    for v in vl.get('vias', []):
        have_via[v['net']].append((float(v['x']), float(v['y'])))

    residual, done = [], []
    stats = {}
    for e in plan:
        n = e['net']
        if e.get('failed') or not e.get('lines'):
            residual.append(e)
            continue
        miss = 0
        for s in e['lines']:
            k = seg_key(LAP[s['Layer']], s['X1'], s['Y1'], s['X2'], s['Y2'])
            if k not in have_seg[n]:
                miss += 1
        vmiss = 0
        for (x, y) in e.get('vias') or []:
            if not any(abs(x - hx) <= TOL and abs(y - hy) <= TOL for hx, hy in have_via[n]):
                vmiss += 1
        stats[n] = (len(e['lines']), miss, len(e.get('vias') or []), vmiss)
        if miss == 0 and vmiss == 0:
            done.append(n)
        else:
            residual.append(e)
    json.dump(residual, open(sys.argv[4], 'w', encoding='utf-8'), ensure_ascii=False)
    nsegs = sum(len(e['lines']) for e in residual)
    nvias = sum(len(e.get('vias') or []) for e in residual)
    print(f'plan nets={len(plan)} fully-present={len(done)} residual={len(residual)} '
          f'({nsegs} segs, {nvias} vias)')
    for n in done[:8]:
        print('   present:', n)
    part = {n: v for n, v in stats.items() if v[1] or v[3]}
    for n, v in list(part.items())[:12]:
        print('   partial:', n, 'segs missing', v[1], '/', v[0], 'vias missing', v[3], '/', v[2])


if __name__ == '__main__':
    main()
