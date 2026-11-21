#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""诊断 strict_check_all 违规对：打印具体器件/焊盘，便于修正布局。"""
import json, sys, math, re
from collections import Counter

dump = json.load(open(sys.argv[1], encoding='utf-8'))
comps = [c for c in dump['comps'] if c.get('des')]
CLEAR = 6.0; EDGE = 11.8; THSMD_MIN = 25.0

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

pads = []
for c in comps:
    for p in c.get('pins', []):
        pa = p.get('pad') or []
        r = max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5
        pads.append((float(p['x']), float(p['y']), r, p.get('net') or '', c['des'], c.get('layer'), p.get('n')))

# 1 同层间隙
v = []
for i in range(len(pads)):
    x1,y1,r1,n1,d1,l1,pn1 = pads[i]
    for j in range(i+1,len(pads)):
        x2,y2,r2,n2,d2,l2,pn2 = pads[j]
        if d1==d2 or l1!=l2: continue
        if n1 and n2 and n1==n2: continue
        g = math.hypot(x1-x2,y1-y2)-r1-r2
        if g < CLEAR: v.append((d1,pn1,d2,pn2,round(g,1),l1))
print(f'[同层间隙] {len(v)} 对:')
cnt = Counter((a[0],a[2]) for a in v)
for (a,b),n in cnt.most_common(): print(f'   {a} <-> {b}: {n} 对')
for a in v[:10]: print('   e.g.',a)

# 3 本体
bmap = {}
for c in comps:
    L,W_ = fpLW(c.get('fp'))
    if not L: continue
    rot = abs(c.get('rot',0))%180; w,h = (W_,L) if rot==90 else (L,W_)
    x,y = float(c['x']),float(c['y'])
    bmap[c['des']] = (x-w/2, y-h/2, x+w/2, y+h/2, c.get('layer'))
bo = []
ds=list(bmap)
for i in range(len(ds)):
    for j in range(i+1,len(ds)):
        a,b = bmap[ds[i]],bmap[ds[j]]
        if a[4]!=b[4]: continue
        ox=min(a[2],b[2])-max(a[0],b[0]); oy=min(a[3],b[3])-max(a[1],b[1])
        if ox>0 and oy>0 and ox*oy>4: bo.append((ds[i],ds[j],round(ox*oy,1)))
print(f'[本体] {len(bo)} 对:', bo)

# 4 异层 TH-SMD real overlap
th=[p for p in pads if p[5]==1 and p[4].startswith('U')]
smd=[p for p in pads if p[5]==2 and p[4].startswith(('Q','R'))]
over=[]
for a in th:
    for b in smd:
        if a[3] and b[3] and a[3]==b[3]: continue
        g=math.hypot(a[0]-b[0],a[1]-b[1])-a[2]-b[2]
        if g<0: over.append((round(g,1),a[4],b[4],a[1],b[1]))
cnt=Counter((a[1],a[2]) for a in over)
print(f'[异层TH-SMD真实重叠] {len(over)} 对:')
for (a,b),n in cnt.most_common(): print(f'   {a} <-> {b}: {n} 对')
