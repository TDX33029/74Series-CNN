import json
from collections import defaultdict

D = r'D:\Document\tempPrj\74Series-CNN\tools\plan_work\data\B06-2_board.json'
d = json.load(open(D, encoding='utf-8'))
comps = d['comps']

def nets(c): return [p.get('net','') for p in c['pins']]

leds = [c for c in comps if c['des'].startswith('LED')]
qs   = [c for c in comps if c['des'].startswith('Q')]
rs   = [c for c in comps if c['des'].startswith('R')]

print('=== LED pad nets ===')
for c in sorted(leds, key=lambda x: x['des']):
    print(c['des'], [(p['n'], p['net']) for p in c['pins']])

print()
print('=== R pad nets ===')
for c in sorted(rs, key=lambda x: x['des']):
    print(c['des'], [(p['n'], p['net']) for p in c['pins']])

print()
print('=== Q pad nets ===')
for c in sorted(qs, key=lambda x: x['des']):
    print(c['des'], [(p['n'], p['net']) for p in c['pins']])
