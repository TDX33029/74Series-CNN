#!/usr/bin/env python3
"""核查9个未布信号网的焊盘位置+周边占用。只读。"""
import sys, json
from collections import Counter, defaultdict
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

D = json.load(open('tools/route_b01/B01_power_done.json', encoding='utf-8'))
comps = D['components']
lines = D['copper']['lines']
pours = D['copper'].get('pours', [])

T9 = ['RESULT_VALID_CLEAR_N', 'DONE', 'ERROR', 'RESULT_VALID', 'START',
      'TC11', 'TC4', 'TC_CARRY3', '$1N2388']

def netkey(n):
    return n.replace('/B01_S01_SUPERVISOR/', '')

# 每个目标网的焊盘
for t in T9:
    pads = []
    for c in comps:
        for p in c.get('pads', []):
            pn = p.get('net', '')
            if netkey(pn) == t:
                pads.append((c['designator'], p.get('number') or p.get('padNumber') or p.get('n'),
                             p.get('x'), p.get('y'), p.get('layer'), c.get('layer')))
    print('\n[%s] pads=%d' % (t, len(pads)))
    for x in pads:
        print('   ', x)

print('\n=== 铺铜 pours ===')
for po in pours:
    print('  net=%s layer=%s id=%s' % (po.get('net'), po.get('layer'), po.get('primitiveId')))
