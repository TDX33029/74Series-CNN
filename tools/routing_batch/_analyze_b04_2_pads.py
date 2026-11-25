#!/usr/bin/env python3
"""Quantify TH pad spacing violations on B04-2 from authoritative DRC."""
import json
from collections import Counter

base = 'tools/routing_batch/applied/B04-2_CONV1/'
d = json.load(open(base + '_retry_before_drc.json', encoding='utf-8'))
cl = [v for v in d['violations']
      if 'clearance' in (v.get('rule') or '').lower()]

p2p = [v for v in cl if (v.get('objType') or '') == 'TH Pad to TH Pad']
print('TH Pad to TH Pad violations:', len(p2p))

# extract designator.pad pairs from messages
import re
pairs = Counter()
for v in p2p:
    m = v.get('message') or ''
    # e.g. "LED_B_LAT_D4_1 to (/B04_S07_CONV1/C1_S12_9): U7087_1 distance is 0.064mm"
    refs = re.findall(r'\b([A-Z]+\d+_\d+|U\d+_\d+)\b', m)
    if len(refs) >= 2:
        pair = tuple(sorted(refs[:2]))
        pairs[pair] += 1
    else:
        pairs[('?' + m[:40],)] += 1

print('distinct pad-pairs:', len(pairs))
print('\nTop 25 overlapping/over-close pad pairs:')
for pair, c in pairs.most_common(25):
    if len(pair) == 2:
        print('  %3d x  %s  <->  %s' % (c, pair[0], pair[1]))
    else:
        print('  %3d x  %s' % (c, pair[0]))

# designator-level frequency
des = Counter()
for pair, c in pairs.items():
    for r in pair:
        mm = re.match(r'([A-Z]+\d+)_\d+', r)
        if mm:
            des[mm.group(1)] += c
print('\nTop 20器件 by violation count:')
for k, v in des.most_common(20):
    print('  %4d  %s' % (v, k))
print('\ntotal distinct器件 involved:', len(des))
