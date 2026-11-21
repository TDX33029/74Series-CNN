#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, sys, re, collections

b=json.load(open(sys.argv[1],encoding='utf-8'))
comps={c['des']:c for c in b['comps']}
chips=[c for c in b['comps'] if c['des'].startswith('U')]
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()
def body_L(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return float(m.group(1))*1000/25.4 if m else 800.0
def pad_hw(c):
    xs=[]
    for p in c['pins']:
        pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        xs+=[p['x']-r-c['x'],p['x']+r-c['x']]
    return max(max(xs),-min(xs))
def pad_vh(c):
    ys=[]
    for p in c['pins']:
        pa=p.get('pad') or [];r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        ys+=[p['y']-r-c['y'],p['y']+r-c['y']]
    return max(max(ys),-min(ys))

L={c['des']:body_L(c['fp']) for c in chips}
HW={c['des']:pad_hw(c) for c in chips}
VH={c['des']:pad_vh(c) for c in chips}

print('=== PER-CHIP GEOMETRY ===')
for c in sorted(chips,key=lambda c:(c['x'],-c['y'])):
    d=c['des']
    print(f"{d:8s} x={c['x']:6.0f} L={L[d]:6.1f} HW={HW[d]:6.1f} VH={VH[d]:6.1f} ytop={c['y']+VH[d]:8.1f} ybot={c['y']-VH[d]:8.1f}")

COLS=sorted(set(round(c['x']) for c in chips))
print('\n=== COLUMN CAPACITY (pad extents, usable y[-3216,-12]) ===')
for x in COLS:
    cl=[c for c in chips if round(c['x'])==x]
    sumL=sum(L[c['des']] for c in cl)
    # worst pad top/bottom total
    print(f"x={x}: n={len(cl)} sumL={sumL:.1f} ; if 12mil gaps span={sumL+12*(len(cl)-1):.1f} ; "
          f"max span avail ~3204 -> gap_avg={((3204-sumL)/max(len(cl)-1,1)):.1f}")

# pin ideal y
j=next(c for c in b['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
print(f'\n=== J nets: {len(net_y)} non-power nets ===')

ideal={};npin={}
for c in chips:
    d=c['des']
    ns=set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ideal[d]=sum(net_y[n] for n in ns)/len(ns) if ns else None
    npin[d]=len(ns)
print('=== CHIP ideal y / npin (sorted by ideal y) ===')
for d in sorted([d for d in ideal if ideal[d] is not None],key=lambda d:ideal[d]):
    print(f"  {d:8s} ideal={ideal[d]:8.0f} npin={npin[d]:2d} curx={comps[d]['x']:.0f} cury={comps[d]['y']:.0f}")
nonechips=[d for d in ideal if ideal[d] is None]
print('  chips w/o J net:',nonechips)

# strong connections between chips
uw=collections.Counter();net2u=collections.defaultdict(set)
for c in chips:
    for p in c['pins']:
        if p['net'] and norm(p['net']) not in SKIP:net2u[p['net']].add(c['des'])
for n,us in net2u.items():
    us=sorted(us)
    for a in range(len(us)):
        for b2 in range(a+1,len(us)):uw[(us[a],us[b2])]+=1
print(f'\n=== TOP 25 STRONG CHIP PAIRS (shared nets) ===')
for (a,b2),n in uw.most_common(25):
    print(f"  {a} - {b2}: {n}")

# LED names
leds=[c['des'] for c in b['comps'] if c['des'].upper().startswith('LED')]
print('\n=== LED NAMES ===',leds)
