#!/usr/bin/env python3
"""精确统计芯片外框面积、固定件(LED/J)占用区，判断正面可摆放空间。"""
import json, sys
data=json.load(open(sys.argv[1],encoding='utf-8'))
comps=data['comps']
U=[c for c in comps if c['des'].startswith('U')]
def wh(c):
    b=c['bbox']; return b['maxX']-b['minX'], b['maxY']-b['minY']
tot=0
print('芯片外框(w x h):')
for c in sorted(U,key=lambda c:c['des']):
    w,h=wh(c); tot+=w*h
    print(f"  {c['des']:8s} {w:6.1f}x{h:6.1f}  area={w*h:9.0f}  fp={c['fp']}")
print(f'芯片外框总面积 = {tot:,.0f} mil^2')
print(f'板框总面积 = {3937.0079*3228.3465:,.0f} mil^2')

# fixed front-side keepout: J + LED*
print('\n固定件(正面 J/LED)外框:')
for c in comps:
    if c['des'].startswith('J') or c['des'].startswith('LED'):
        b=c['bbox']
        print(f"  {c['des']:14s} layer={c['layer']} rot={c['rot']:.0f} "
              f"bbox x[{b['minX']:.0f},{b['maxX']:.0f}] y[{b['minY']:.0f},{b['maxY']:.0f}]")

# layer distribution
import collections
print('\nlayer 分布:', dict(collections.Counter(c['layer'] for c in comps)))
