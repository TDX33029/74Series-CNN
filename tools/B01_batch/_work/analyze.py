#!/usr/bin/env python3
"""离线解析 B01_SUPERVISOR board.json，建立几何基线（只读，不碰EDA）。"""
import json, re, collections, sys

P = r'D:\Document\tempPrj\74Series-CNN\tools\B01_batch\data\B01_SUPERVISOR_board.json'
d = json.load(open(P, encoding='utf-8'))
print('top keys:', list(d.keys()))
print('comps:', len(d['comps']), 'allPads:', len(d.get('allPads', [])), 'outline:', len(d.get('outline', [])))

def fp_LW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

# ---- outline ----
for o in d.get('outline', []):
    print('outline:', o.get('id'), 'layer', o.get('layer'), 'polygon', o.get('polygon'))
poly = next(o['polygon'] for o in d['outline'] if o.get('polygon') and o['polygon'][0]=='R')
BX0 = float(poly[1]); BY1 = float(poly[2]); BX1 = BX0+float(poly[3]); BY0 = BY1-float(poly[4])
print(f'board real: x[{BX0},{BX1}] y[{BY0},{BY1}]')

# ---- group counts ----
grp = collections.Counter()
for c in d['comps']:
    des = c['des']
    k = 'U' if des.startswith('U') else ('LED' if des.startswith('LED') else ('J' if des.startswith('J') else des.rstrip('0123456789')))
    grp[k]+=1
print('groups:', dict(grp))

# ---- U chips ----
Us = [c for c in d['comps'] if c['des'].startswith('U')]
print(f'\n=== U chips count={len(Us)} ===')
cols = collections.defaultdict(list)
for c in Us:
    L,W = fp_LW(c['fp'])
    pad_r = []
    for p in c['pins']:
        pa = p.get('pad') or []
        if len(pa)>=3: pad_r.append(max(pa[1],pa[2])/2)
    cols[round(c['x'])].append(c)
    print(f"{c['des']:8s} x={c['x']:8.1f} y={c['y']:9.1f} rot={c.get('rot')} layer={c.get('layer')} fp={c.get('fp'):28s} L={L:.1f} W={W:.1f} pins={len(c['pins'])} maxpadR={max(pad_r) if pad_r else 0:.1f}")
print('\nU columns (x -> count, y range):')
for x in sorted(cols):
    ys = [c['y'] for c in cols[x]]
    print(f'  x={x:6d}  n={len(cols[x])}  y max={max(ys):.1f} min={min(ys):.1f}  des={[c["des"] for c in sorted(cols[x],key=lambda c:-c["y"])]}')

# ---- LED ----
LEDs = [c for c in d['comps'] if c['des'].startswith('LED')]
print(f'\n=== LED count={len(LEDs)} ===')
print('x set:', sorted(set(round(c['x'],1) for c in LEDs)))
print('rot set:', sorted(set(c.get('rot') for c in LEDs)))
print('layer set:', sorted(set(c.get('layer') for c in LEDs)))
ys = sorted([c['y'] for c in LEDs])
print('y list desc:', ys)
print('pitch diff set:', sorted(set(round(ys[i]-ys[i+1],1) for i in range(len(ys)-1))))

# ---- back-side modules Q/R/RP ----
for pref in ['Q','R','RP']:
    cc = [c for c in d['comps'] if c['des'].startswith(pref)]
    print(f'\n=== {pref} count={len(cc)} ===')
    xs = [c['x'] for c in cc]; yv=[c['y'] for c in cc]
    print(f'x range [{min(xs):.1f},{max(xs):.1f}]  y range [{min(yv):.1f},{max(yv):.1f}]')
    print('layer set:', collections.Counter(c.get('layer') for c in cc))
    print('x histogram:', sorted(collections.Counter(round(x) for x in xs).items()))
    if pref=='Q':
        for c in sorted(cc,key=lambda c:-c['y']):
            print(f"  {c['des']:8s} x={c['x']:8.1f} y={c['y']:9.1f} rot={c.get('rot')} layer={c.get('layer')} fp={c.get('fp')}")

# ---- J ----
print('\n=== J ===')
for c in d['comps']:
    if c['des'].startswith('J'):
        print(c['des'], 'x',c['x'],'y',c['y'],'rot',c.get('rot'),'layer',c.get('layer'),'fp',c.get('fp'),'pins',len(c['pins']),'bbox',c.get('bbox'))
        pys = [p['y'] for p in c['pins']]
        print('pin y range', min(pys), max(pys))
