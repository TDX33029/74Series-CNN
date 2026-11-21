#!/usr/bin/env python3
import json, re, sys
from collections import defaultdict, Counter

b=json.load(open('tools/B08_batch/data/B08-4_FC1_board.json',encoding='utf-8'))
comps=b['comps']
J=[c for c in comps if c['des'].startswith('J')][0]
jnets={}
for p in J['pins']:
    n=p.get('net')
    if n: jnets.setdefault(n,[]).append(p['y'])
jy={n:sum(v)/len(v) for n,v in jnets.items()}
print('J nets:',len(jnets))

Us=[c for c in comps if c['des'].startswith('U')]
rows=[]
for c in Us:
    nets=set(p.get('net') for p in c['pins'] if p.get('net'))
    hits=[(n,jy[n]) for n in nets if n in jy]
    ideal=sum(y for n,y in hits)/len(hits) if hits else None
    rows.append((len(hits), ideal, c['des'], c['fp']))

for n,ideal,d,fp in sorted(rows,key=lambda r:(-r[0], -(r[1] if r[1] is not None else 0))):
    print(f'{d} nJ={n:2d} ideal={ideal if ideal is None else round(ideal,1)} fp={fp}')

# strong connections between U pairs: shared nets (excluding common power/clock/gnd)
common=defaultdict(set)
for c in Us:
    for p in c['pins']:
        n=p.get('net')
        if n: common[n].add(c['des'])
pairs=Counter()
for n,s in common.items():
    if len(s)>1 and n not in ('GND','+5V','CLK','+VLED'):
        ss=sorted(s)
        for i in range(len(ss)):
            for j in range(i+1,len(ss)):
                pairs[(ss[i],ss[j])]+=1
print('\nTop shared-net U pairs:')
for (a,bb),n in pairs.most_common(40): print(a,bb,n)
