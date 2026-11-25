#!/usr/bin/env python3
"""Test: does a Y offset between adjacent DIP columns clear the 6 mil pad gap?"""
import json, sys
sys.path.insert(0, 'tools/routing_batch/applied/B04-2_CONV1/retry2/scripts')
from pmodel import gap_mil

dump = json.load(open(sys.argv[1], encoding='utf-8'))
by = {c['designator']: c for c in dump['components']}
def pad(des, num, dx=0.0, dy=0.0):
    for p in by[des]['pads']:
        if p['padNumber'] == num:
            q = dict(p); q['x'] = p['x']+dx; q['y'] = p['y']+dy
            return q
    raise KeyError((des, num))

# single facing pair
print('U7049.1(dip20,7) vs U7054.20(dip20): gap by dy')
for dy in (0, 15, 20, 21, 25, 30, 40, 50):
    print('  dy=%2d  gap=%.2f mil' % (dy, gap_mil(pad('U7049','1'), pad('U7054','20',0,dy))))
print('U7051.1(dip16,63circle) vs U7058.1: gap by dy')
for dy in (0, 15, 20, 22, 25, 30, 40, 50):
    print('  dy=%2d  gap=%.2f mil' % (dy, gap_mil(pad('U7051','1'), pad('U7058','1',0,dy))))
print('U7077.28(dip28) vs U7079.28: gap by dy')
for dy in (0, 15, 20, 25, 30, 40, 50):
    print('  dy=%2d  gap=%.2f mil' % (dy, gap_mil(pad('U7077','28'), pad('U7079','28',0,dy))))
print('U7085.1 vs U7088.1: gap by dy')
for dy in (0, 15, 20, 25, 30, 40, 50):
    print('  dy=%2d  gap=%.2f mil' % (dy, gap_mil(pad('U7085','1'), pad('U7088','1',0,dy))))
