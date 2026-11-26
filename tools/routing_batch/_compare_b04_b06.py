#!/usr/bin/env python3
"""Compare B04-2_CONV1 and B06-2_CONV2 component layout geometry."""
import json
import re
from collections import Counter

P = 'tools/routing_batch/data/%s.json'


def load(n):
    return json.load(open(P % n, encoding='utf-8'))


def comp_index(d):
    out = {}
    for c in d.get('components', []):
        ref = c.get('designator') or c.get('ref') or c.get('name')
        if not ref:
            continue
        ps = c.get('pads') or []
        xs = [p.get('x') for p in ps if isinstance(p.get('x'), (int, float))]
        ys = [p.get('y') for p in ps if isinstance(p.get('y'), (int, float))]
        out[ref] = {'x': c.get('x'), 'y': c.get('y'),
                    'rotation': c.get('rotation'), 'layer': c.get('layer'),
                    'npads': len(ps),
                    'bbox': (min(xs), max(xs), min(ys), max(ys)) if xs and ys else None}
    return out

a = load('B04-2_CONV1')
b = load('B06-2_CONV2')
ca, cb = comp_index(a), comp_index(b)
print('B04-2 components', len(ca), 'B06-2 components', len(cb))
common = sorted(set(ca) & set(cb))
print('common designators', len(common))

# compare normalized geometry: relative positions within same designator set
same_exact = 0
same_offset = 0
for r in common:
    x1, y1 = ca[r]['x'], ca[r]['y']
    x2, y2 = cb[r]['x'], cb[r]['y']
    if x1 is None or x2 is None:
        continue
    if abs(x1 - x2) < 0.5 and abs(y1 - y2) < 0.5:
        same_exact += 1
print('same exact anchor coords:', same_exact, '/', len(common))

# compare pad bbox width/height per designator (footprint shape)
shape_same = 0
for r in common:
    ba, bb = ca[r]['bbox'], cb[r]['bbox']
    if ba and bb and all(abs(u - v) < 3 for u, v in zip(ba, bb)):
        shape_same += 1
print('same pad bbox shape:', shape_same, '/', len(common))

# baseline DRC clearance comparison
for n in ('B04-2_CONV1', 'B06-2_CONV2'):
    d = json.load(open('tools/routing_batch/data/%s_drc_before.json' % n, encoding='utf-8'))
    cl = [v for v in d['violations'] if 'clearance' in (v.get('rule') or '').lower()]
    print('\n', n, 'baseline total', d['total'], 'counts', d['counts'])
    print('  clearance types', Counter(v.get('objType') for v in cl))
