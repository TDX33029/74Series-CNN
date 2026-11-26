#!/usr/bin/env python3
"""Compare B04-2 vs B06-2 by geometric layout pattern, ignoring designators."""
import json
from collections import Counter

P = 'tools/routing_batch/data/%s.json'


def load(n):
    return json.load(open(P % n, encoding='utf-8'))


def comps(n):
    d = load(n)
    out = []
    for c in d.get('components', []):
        ref = c.get('designator') or c.get('ref') or c.get('name')
        ps = c.get('pads') or []
        xs = [p['x'] for p in ps if isinstance(p.get('x'), (int, float))]
        ys = [p['y'] for p in ps if isinstance(p.get('y'), (int, float))]
        if not xs or not ys:
            continue
        w = max(xs) - min(xs)
        h = max(ys) - min(ys)
        out.append({'ref': ref, 'x': c.get('x'), 'y': c.get('y'),
                    'npads': len(ps), 'w': w, 'h': h,
                    'bx': (min(xs), max(xs)), 'by': (min(ys), max(ys))})
    return out

a = comps('B04-2_CONV1')
b = comps('B06-2_CONV2')
print('B04-2 comps with pad bbox', len(a), 'B06-2', len(b))
print('\nB04-2 pad-count histogram', Counter(c['npads'] for c in a))
print('B06-2 pad-count histogram', Counter(c['npads'] for c in b))
print('\nB04-2 bbox size histogram (w,h rounded)',
      Counter((round(c['w']/50)*50, round(c['h']/50)*50) for c in a).most_common(8))
print('B06-2 bbox size histogram (w,h rounded)',
      Counter((round(c['w']/50)*50, round(c['h']/50)*50) for c in b).most_common(8))

# bounding box of whole board components
for name, arr in (('B04-2', a), ('B06-2', b)):
    xs = [c['x'] for c in arr if c['x'] is not None]
    ys = [c['y'] for c in arr if c['y'] is not None]
    print(name, 'anchor range x', min(xs), max(xs), 'y', min(ys), max(ys))

# print grid layout of large DIP parts (>12 pads) sorted by y then x
for name, arr in (('B04-2', a), ('B06-2', b)):
    big = sorted([c for c in arr if c['npads'] >= 16],
                 key=lambda c: (c['y'] or 0, c['x'] or 0))
    print('\n===', name, 'DIP>=16 layout (ref, x, y, npads) ===')
    for c in big:
        print('  %-10s %8.1f %9.1f  %2d' % (c['ref'], c['x'] or 0, c['y'] or 0, c['npads']))
