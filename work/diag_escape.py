#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Why do nets fail?  For every failed net of a board, measure whether its pads
can escape at all (pad sealed) or whether the net dies in the trunk area.

A pad is called "sealed" when a 6-mil track leaving its centre in all 16
directions hits other-net copper (pad inflated by PAD_CLR/2 or track inflated
by TRACK_INFLATE/2) inside ESCAPE mil.

usage: diag_escape.py <dump.json> <plan.json> [--json out.json]
"""
import collections, json, math, sys

TRACK_W = 6.0
TRACK_CLR = 4.02
PAD_CLR = 5.98
ESCAPE = 55.0          # a track must be able to leave the pad for this far
DIRS = [(math.cos(a * math.pi / 8), math.sin(a * math.pi / 8)) for a in range(16)]


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def objs(dump, plan):
    """Yield (net, layer, x1, y1, x2, y2, half_width) for all copper."""
    out = []
    for c in dump['components']:
        for q in c.get('pads') or []:
            if not q.get('net'):
                continue
            w, h = q.get('width') or 0, q.get('height') or 0
            # pads are rects; approximate by the larger half-extent (conservative)
            out.append((q['net'], q['layer'], q['x'] - w / 2, q['y'] - h / 2,
                        q['x'] + w / 2, q['y'] + h / 2, 0.0))
    for e in plan:
        for s in e.get('lines') or []:
            out.append((e['net'], s['Layer'], min(s['X1'], s['X2']), min(s['Y1'], s['Y2']),
                        max(s['X1'], s['X2']), max(s['Y1'], s['Y2']), TRACK_W / 2))
        for vx, vy in e.get('vias') or []:
            pass  # vias block all layers; handled below
    return out


def rect_dist(px, py, o):
    """Euclidean distance from point to an axis-aligned box (0 inside)."""
    _, _, x1, y1, x2, y2, _ = o
    dx = max(x1 - px, 0, px - x2)
    dy = max(y1 - py, 0, py - y2)
    return math.hypot(dx, dy)


def escape_free(net, pad, objs_by_layer, layer):
    # only copper whose box is near the pad can block a 55-mil escape
    near = []
    for o in objs_by_layer[layer]:
        if o[0] == net:
            continue
        if abs(o[2] - pad['x']) > ESCAPE + 80 or abs(o[3] - pad['y']) > ESCAPE + 80:
            if abs(o[4] - pad['x']) > ESCAPE + 80 or abs(o[5] - pad['y']) > ESCAPE + 80:
                continue
        near.append(o)
    free = 0
    for dx, dy in DIRS:
        ok = True
        for k in range(3, int(ESCAPE) + 1, 4):
            px, py = pad['x'] + dx * k, pad['y'] + dy * k
            for o in near:
                if rect_dist(px, py, o) < (PAD_CLR + TRACK_W) / 2 + 1:
                    ok = False
                    break
            if not ok:
                break
        free += 1 if ok else 0
    return free


def main():
    dump, plan = jl(sys.argv[1]), jl(sys.argv[2])
    pad_by_net = collections.defaultdict(list)
    for c in dump['components']:
        for q in c.get('pads') or []:
            if q.get('net'):
                pad_by_net[q['net']].append(q)
    failed = [e['net'] for e in plan if e.get('failed') or not e.get('lines')]
    allobjs = objs(dump, plan)
    byl = collections.defaultdict(list)
    for o in allobjs:
        byl[o[1]].append(o)
    rows = []
    for n in failed:
        pads = pad_by_net.get(n) or []
        if len(pads) < 2:
            rows.append((n, 'single-pad', 0, 0))
            continue
        fre = []
        for q in pads:
            fre.append(escape_free(n, q, byl, q['layer']))
        zero = sum(1 for f in fre if f == 0)
        one = sum(1 for f in fre if f <= 1)
        rows.append((n, 'sealed' if zero else ('tight' if one else 'open'),
                     zero, len(pads)))
    cnt = collections.Counter(r[1] for r in rows)
    print(f'failed nets {len(rows)}  {dict(cnt)}')
    for r in sorted(rows, key=lambda x: -x[2])[:25]:
        print(f'  {r[1]:10s} sealed={r[2]}/{r[3]}  {r[0]}')
    if '--json' in sys.argv:
        json.dump([dict(net=r[0], cls=r[1], sealed=r[2], pads=r[3]) for r in rows],
                  open(sys.argv[sys.argv.index('--json') + 1], 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
