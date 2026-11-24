#!/usr/bin/env python3
"""Offline format / whitelist / bbox / angle checker for a plan-apply JSON array.

Usage: python -I _check_plan.py <board.json> <needs.json> <plan.json>
Exit 0 = PASS, 1 = violations.
"""
import json
import math
import sys

board = json.load(open(sys.argv[1], encoding='utf-8'))
needs = json.load(open(sys.argv[2], encoding='utf-8'))
plan = json.load(open(sys.argv[3], encoding='utf-8'))
needset = set(needs)
ob = board['outline']['bbox']
X0, Y0, X1, Y1 = ob['minX'], ob['minY'], ob['maxX'], ob['maxY']
POWER = {'GND', '+5V', '+VLED'}

viol = []
seen = set()
nets = []
ang = {'H': 0, 'V': 0, '45': 0, 'BAD': 0}
nlines = nvias = 0
length = 0.0
per_net = []
for i, e in enumerate(plan):
    if not isinstance(e, dict):
        viol.append('entry %d not object' % i); continue
    missing = {'net', 'width', 'lines', 'vias', 'failed'} - set(e)
    if missing:
        viol.append('entry %d missing %s' % (i, sorted(missing))); continue
    n = e['net']
    nets.append(n)
    if n in seen:
        viol.append('duplicate net %s' % n)
    seen.add(n)
    if n in POWER:
        viol.append('power net in plan: %s' % n)
    if n not in needset:
        viol.append('net not in needs: %s' % n)
    if e['width'] != 10:
        viol.append('%s width != 10' % n)
    if e['failed'] is not False:
        viol.append('%s failed != false' % n)
    nl = nv = 0
    for ln in e['lines']:
        if set(ln) != {'Layer', 'X1', 'Y1', 'X2', 'Y2'}:
            viol.append('%s bad line keys' % n); continue
        l = ln['Layer']
        if not isinstance(l, int) or not 0 <= l <= 5:
            viol.append('%s bad Layer %s' % (n, l))
        x1, y1, x2, y2 = ln['X1'], ln['Y1'], ln['X2'], ln['Y2']
        for x, y in ((x1, y1), (x2, y2)):
            if not (X0 <= x <= X1 and Y0 <= y <= Y1):
                viol.append('%s line endpoint out of bbox (%s,%s)' % (n, x, y))
        dx, dy = abs(x2 - x1), abs(y2 - y1)
        if dy < 1e-9:
            ang['H'] += 1
        elif dx < 1e-9:
            ang['V'] += 1
        elif abs(dx - dy) < 1e-6:
            ang['45'] += 1
        else:
            ang['BAD'] += 1
            viol.append('%s non-standard angle seg (%.1f,%.1f)' % (n, x1, y1))
        nlines += 1; nl += 1
        length += math.hypot(dx, dy)
    for v in e['vias']:
        if not isinstance(v, (list, tuple)) or len(v) != 2:
            viol.append('%s bad via %s' % (n, v)); continue
        x, y = v
        if not (X0 <= x <= X1 and Y0 <= y <= Y1):
            viol.append('%s via out of bbox (%s,%s)' % (n, x, y))
        nvias += 1; nv += 1
    per_net.append((n, nl, nv))

missing_nets = sorted(needset - seen)
total_seg = ang['H'] + ang['V'] + ang['45'] + ang['BAD']
pct = 100.0 * (total_seg - ang['BAD']) / total_seg if total_seg else 100.0
print('plan nets:', len(nets), '/ needs:', len(needset))
print('lines:', nlines, 'vias:', nvias, 'length_mil: %.1f' % length)
print('angles:', ang, 'compliance %.3f%%' % pct)
print('nets not routed (%d): %s' % (len(missing_nets), ','.join(missing_nets)))
print('violations (%d):' % len(viol))
for x in viol[:40]:
    print('  ', x)
print('RESULT', 'PASS' if not viol else 'FAIL')
sys.exit(0 if not viol else 1)
