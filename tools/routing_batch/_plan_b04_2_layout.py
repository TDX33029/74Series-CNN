#!/usr/bin/env python3
"""Analyze B04-2 TH-pad collisions and propose minimal component shifts.

Input: baseline DRC + current dump. For each TH Pad to TH Pad violation, extract
the two designators, compute their centers, and greedily propose shifts that
separate the two bboxes with >= 20 mil pad-edge clearance.
"""
import json
import re
from collections import defaultdict

BASE = 'tools/routing_batch/applied/B04-2_CONV1/'
drc = json.load(open(BASE + '_layout_before_drc.json', encoding='utf-8'))
dump = json.load(open(BASE + '_layout_before_dump.json', encoding='utf-8'))

# component lookup by designator
comps = {}
for comp in dump.get('components', []):
    ref = comp.get('designator') or comp.get('ref') or comp.get('name')
    if ref:
        comps[ref] = comp
print('components', len(comps))

# pad centers per component
pads = defaultdict(list)
for comp in dump.get('components', []):
    ref = comp.get('designator') or comp.get('ref') or comp.get('name')
    for p in comp.get('pads') or []:
        if p.get('layer') in (1, 2, 11, 12) or p.get('hole'):
            pads[ref].append((p.get('x'), p.get('y'), p))

# extract ref pairs from TH Pad to TH Pad messages
pairs = []
for v in drc['violations']:
    if (v.get('objType') or '') != 'TH Pad to TH Pad':
        continue
    m = v.get('message') or ''
    refs = re.findall(r'\b([A-Z]+\d+_\d+|U\d+_\d+)\b', m)
    if len(refs) < 2:
        continue
    r1, r2 = refs[0].rsplit('_', 1)[0], refs[1].rsplit('_', 1)[0]
    dist = re.search(r'distance is ([\d.]+)mm', m)
    pairs.append((r1, r2, float(dist.group(1)) if dist else 0))

# count collisions per ref
cnt = defaultdict(int)
for a, b, _ in pairs:
    cnt[a] += 1
    cnt[b] += 1

print('TH-pad collision pairs:', len(pairs), 'designators:', len(cnt))
print('\nTop 25 colliding designators:')
for r, c in sorted(cnt.items(), key=lambda x: -x[1])[:25]:
    comp = comps.get(r, {})
    ps = pads.get(r, [])
    xs = [p[0] for p in ps if p[0] is not None]
    ys = [p[1] for p in ps if p[1] is not None]
    print('  %3d %-10s anchor=(%s,%s) pads=%d x=[%s..%s] y=[%s..%s]' % (
        c, r, comp.get('x'), comp.get('y'), len(ps),
        round(min(xs), 1) if xs else '-', round(max(xs), 1) if xs else '-',
        round(min(ys), 1) if ys else '-', round(max(ys), 1) if ys else '-'))
