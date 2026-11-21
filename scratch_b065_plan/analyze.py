#!/usr/bin/env python3
import json, re, collections, math, sys

BOARD='D:/Document/tempPrj/74Series-CNN/tools/B06_batch/data/B06-5_CONV2_board.json'
b=json.load(open(BOARD,encoding='utf-8'))
cs=b['comps']

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)

def kind(d):
    if d.startswith('LED'):return 'LED'
    if d.startswith('RP'):return 'RP'
    if d.startswith('J'):return 'J'
    if d.startswith('U'):return 'U'
    if d.startswith('Q'):return 'Q'
    if d.startswith('R'):return 'R'
    return '?'

print('=== counts ===', dict(collections.Counter(kind(c['des']) for c in cs)))
print('nPads',b.get('nPads'),'allPads',len(b.get('allPads',[])))

print('\n=== U by x group ===')
ug=collections.defaultdict(list)
for c in cs:
    if kind(c['des'])=='U':
        ug[round(c['x'])].append(c)
for x in sorted(ug):
    items=sorted(ug[x],key=lambda c:c['y'])
    print(f'x~{x}: {len(items)} chips')
    for c in items:
        L,W=fpLW(c['fp'])
        print(f"   {c['des']} y={c['y']:.1f} rot={c['rot']} L={L:.1f} W={W:.1f} layer={c['layer']} npins={len(c['pins'])}")

print('\n=== LED ===')
for c in sorted([c for c in cs if kind(c['des'])=='LED'],key=lambda c:c['y']):
    print(f"   {c['des']} x={c['x']:.1f} y={c['y']:.1f} rot={c['rot']} layer={c['layer']} fp={c['fp']}")

print('\n=== Q/R/RP (backside layer2 check) ===')
for c in sorted([c for c in cs if kind(c['des']) in ('Q','R','RP')],key=lambda c:(c['x'],c['y'])):
    print(f"   {c['des']} x={c['x']:.1f} y={c['y']:.1f} rot={c['rot']} layer={c['layer']} fp={c['fp']}")
