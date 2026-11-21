#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, sys, re, collections

b=json.load(open(sys.argv[1],encoding='utf-8'))
comps=b['comps']

def body_L(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None,None)

# group by prefix
groups=collections.Counter()
for c in comps:
    d=c['des']
    pre=re.match(r'[A-Za-z]+',d).group(0)
    groups[pre]+=1
print('=== PREFIX GROUPS ===',dict(groups))

print('\n=== ALL U CHIPS (sorted by x then -y) ===')
us=[c for c in comps if c['des'].startswith('U')]
us.sort(key=lambda c:(c['x'], -c['y']))
for c in us:
    L,W=body_L(c['fp'])
    print(f"{c['des']:8s} x={c['x']:7.1f} y={c['y']:8.1f} rot={c['rot']:5.1f} L={L if L else 0:6.1f} W={W if W else 0:5.1f} pins={len(c['pins']):3d} fp={c['fp'][:40]}")

print('\n=== U x-column histogram ===')
xc=collections.Counter(round(c['x']) for c in us)
for x in sorted(xc):print(f'  x={x}: {xc[x]} chips')

print('\n=== J CONNECTORS ===')
for c in comps:
    if c['des'].startswith('J'):
        nets=collections.Counter(p['net'] for p in c['pins'] if p['net'])
        print(f"{c['des']:8s} x={c['x']:.1f} y={c['y']:.1f} rot={c['rot']} layer={c['layer']} pins={len(c['pins'])} fp={c['fp']}")

print('\n=== LED/Q/R/RP (fixed) sample + counts ===')
for pre in ['LED','Q','R','RP']:
    ps=[c for c in comps if re.match(r'^'+pre+r'\d',c['des'])]
    print(f'  prefix {pre}: {len(ps)} e.g. '+', '.join(f"{c['des']}({c['x']:.0f},{c['y']:.0f},L{c['layer']},r{c['rot']})" for c in ps[:6]))

print('\n=== fp varieties among U ===')
fp=collections.Counter(c['fp'] for c in us)
for f,n in fp.items():print(f'  {n:3d} x {f}')
