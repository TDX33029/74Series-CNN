#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json
from collections import defaultdict
b = json.load(open(r'D:\Document\tempPrj\74Series-CNN\tools\B06_batch\data\B06-1_CONV2_board.json', encoding='utf-8'))
L = json.load(open(r'D:\Document\tempPrj\74Series-CNN\tools\B06_batch\plans\B06-1_CONV2\layout.json', encoding='utf-8'))
cm = {c['des']: c for c in b['comps']}
def pn(d, n):
    for p in cm[d]['pins']:
        if p['n'] == str(n):
            return p.get('net') or ''
    return ''
leds = sorted([(d, v['y']) for d, v in L.items() if d.startswith('LED') and d != 'LEDP1'], key=lambda t: -t[1])
for led, ly in leds:
    q = next(d for d, v in L.items() if d.startswith('Q') and v['y'] == ly)
    rs = sorted([d for d, v in L.items() if d.startswith('R') and not d.startswith('RP') and v['y'] == ly],
                key=lambda d: L[d]['x'])
    print('| %.0f | %s | %s | %s (%s) | %s (%s) |' % (
        ly, led, q, rs[0], pn(rs[0], 2), rs[1], pn(rs[1], 2)))
