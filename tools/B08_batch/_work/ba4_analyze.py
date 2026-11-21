#!/usr/bin/env python3
import json, re, sys

B=json.load(open(sys.argv[1] if len(sys.argv)>1 else 'tools/B08_batch/data/B08-4_FC1_board.json',encoding='utf-8'))

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)

us=[c for c in B['comps'] if c['des'].startswith('U')]
print('=== %d U ==='%len(us))
for c in us:
    L,W=fpLW(c['fp'])
    pins=c['pins']
    # offsets relative to center
    xs=[p['x']-c['x'] for p in pins]; ys=[p['y']-c['y'] for p in pins]
    rs=[max(p['pad'][1],p['pad'][2])/2 for p in pins]
    minx,maxx=min(xs),max(xs); miny,maxy=min(ys),max(ys)
    print('%-7s rot=%-3d L=%7.2f W=%6.2f pins=%2d orig=(%.1f,%.1f) offx[%.1f,%.1f] offy[%.1f,%.1f] rmax=%.1f fp=%s'%(
        c['des'],c['rot'],L or -1,W or -1,len(pins),c['x'],c['y'],minx,maxx,miny,maxy,max(rs),c['fp']))

print()
from collections import Counter
print('=== footprint counts (U) ===')
print(Counter(c['fp'] for c in us))
print()
# all component type counts
def typ(d):
    if d.startswith('U'): return 'U'
    if d.startswith('LED'): return 'LED'
    if d.startswith('Q'): return 'Q'
    if d.startswith('R') and not d.startswith('RP'): return 'R'
    if d.startswith('RP'): return 'RP'
    if d.startswith('J'): return 'J'
    return d
print('=== component type counts ===')
print(Counter(typ(c['des']) for c in B['comps']))
