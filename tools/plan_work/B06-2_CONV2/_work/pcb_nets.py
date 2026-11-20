import json, re
from collections import defaultdict

D = r'D:\Document\tempPrj\74Series-CNN\tools\plan_work\data\B06-2_board.json'
d = json.load(open(D, encoding='utf-8'))
comps = d['comps']

print('=== U8186 pads (PCB) ===')
u8186 = [c for c in comps if c['des']=='U8186'][0]
for p in u8186['pins']:
    print('  pin', p['n'], 'net', p['net'], 'rel', round(p['x']-u8186['x'],1), round(p['y']-u8186['y'],1))

J = [c for c in comps if c['des']=='J20502'][0]
print()
print('=== J pin order (n -> y, col) ===')
jp = sorted(J['pins'], key=lambda p: int(p['n']))
for p in jp:
    print('  pin %2s x=%6.1f y=%8.1f net %s' % (p['n'], p['x'], p['net'] and p['y'] or p['y'], p['net']))
