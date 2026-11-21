#!/usr/bin/env python3
import json, re, sys
from collections import Counter, defaultdict

def fpL(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return round(float(m.group(1))*1000/25.4,2) if m else None

def load(boardp, layoutp=None):
    b=json.load(open(boardp,encoding='utf-8'))
    L=json.load(open(layoutp,encoding='utf-8')) if layoutp else {}
    us={c['des']:c for c in b['comps'] if c['des'].startswith('U')}
    return b,us,L

b7,u7,l7=load('tools/B07_batch/data/B07-1_POOL2_board.json','tools/B07_batch/plans/B07-1_POOL2/layout.json')
b8,u8,l8=load('tools/B08_batch/data/B08-4_FC1_board.json')

print('B07 U fp L multiset:', sorted(Counter(fpL(c['fp']) for c in u7.values()).items()))
print('B08 U fp L multiset:', sorted(Counter(fpL(c['fp']) for c in u8.values()).items()))
print('B07 full fp multiset:', sorted(Counter(c['fp'] for c in u7.values()).items()))
print('B08 full fp multiset:', sorted(Counter(c['fp'] for c in u8.values()).items()))

print('\n=== B07 columns from layout ===')
cols=defaultdict(list)
for d,v in l7.items():
    if d.startswith('U'): cols[round(float(v['x']))].append((v['y'],d))
for x in sorted(cols):
    arr=sorted(cols[x], key=lambda t:-float(t[0]))  # top to bottom (largest y first)
    print(f'col x={x}: n={len(arr)}')
    for i,(y,d) in enumerate(arr):
        L=fpL(u7[d]['fp'])
        gap = '' if i==0 else f"gap={float(arr[i-1][0])-float(y)-(L+fpL(u7[arr[i-1][1]]['fp']))/2:.2f}"
        print(f'   {d} y={float(y):9.1f} L={L:7.1f} fp={u7[d]["fp"]} {gap}')

# pads y half-extent for rot90
def pady(c):
    ys=[p['y'] for p in c['pins']]
    return (max(ys)-min(ys))/2
print('\n=== pad span y (rot0 native) /2 for B08 U ===')
for d in sorted(u8):
    print(d, 'L=%.1f'%fpL(u8[d]['fp']),'padhalfy=%.1f'%pady(u8[d]))
