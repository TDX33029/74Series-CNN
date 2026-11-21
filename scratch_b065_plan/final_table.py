#!/usr/bin/env python3
import json,re
SIM='D:/Document/tempPrj/74Series-CNN/tools/B06_batch/plans/B06-5_CONV2/sim_dump.json'
s=json.load(open(SIM,encoding='utf-8'))
def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4)
def ay(c):
    L,W=fpLW(c['fp']);return L if abs(c['rot'])%180==90 else W
Us=[c for c in s['comps'] if c['des'].startswith('U')]
vert=[c for c in Us if abs(c['rot'])%180==90]
horiz=[c for c in Us if abs(c['rot'])%180==0]
def group(items,tol=80):
    gs=[]
    for c in sorted(items,key=lambda c:c['x']):
        if gs and abs(c['x']-sum(g['x'] for g in gs[-1])/len(gs[-1]))<=tol:gs[-1].append(c)
        else:gs.append([c])
    return gs
print('###VERT###')
for g in group(vert):
    g=sorted(g,key=lambda c:c['y'])
    if len(g)<2:continue
    cx=sum(c['x'] for c in g)/len(g)
    pairs=[]
    for i in range(len(g)-1):
        a,b=g[i],g[i+1]
        pairs.append('%s<->%s=%.2f'%(a['des'],b['des'],abs(a['y']-b['y'])-(ay(a)+ay(b))/2))
    print('x≈%d|n=%d|%s'%(cx,len(g),', '.join(pairs)))
print('###HORIZ###')
for g in group(horiz):
    g=sorted(g,key=lambda c:c['y'])
    if len(g)<2:continue
    cx=sum(c['x'] for c in g)/len(g)
    pairs=[]
    for i in range(len(g)-1):
        a,b=g[i],g[i+1]
        pairs.append('%s<->%s=%.2f'%(a['des'],b['des'],abs(a['y']-b['y'])-(ay(a)+ay(b))/2))
    print('x≈%d|n=%d|%s'%(cx,len(g),', '.join(pairs)))
