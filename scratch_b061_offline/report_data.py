#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, re
L = json.load(open(r'D:\Document\tempPrj\74Series-CNN\tools\B06_batch\plans\B06-1_CONV2\layout.json', encoding='utf-8'))
b = json.load(open(r'D:\Document\tempPrj\74Series-CNN\tools\B06_batch\data\B06-1_CONV2_board.json', encoding='utf-8'))
cm = {c['des']: c for c in b['comps']}
COLX = [380.0, 768.0, 1166.0, 1564.0, 2112.0, 2644.0, 3184.0, 3560.0]
for i, x in enumerate(COLX):
    us = sorted([(d, v) for d, v in L.items() if d.startswith('U') and v['x'] == x], key=lambda t: -t[1]['y'])
    parts = []
    for d, v in us:
        ln = float(re.search(r'L([\d.]+)-', cm[d]['fp']).group(1)) * 1000 / 25.4
        parts.append('%s(%.0f,L%.0f)' % (d, v['y'], ln))
    print('C%d x=%.0f n=%d: %s' % (i + 1, x, len(us), ' ↓ '.join(parts)))
print()
leds = sorted([(d, v) for d, v in L.items() if d.startswith('LED')], key=lambda t: -t[1]['y'])
for d, v in leds:
    print('%8.0f %s' % (v['y'], d))
