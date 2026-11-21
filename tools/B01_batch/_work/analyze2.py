#!/usr/bin/env python3
"""详细分析：理想y、#J连接、列内本体间隙、pad跨度、背面模块pad坐标。只读。"""
import json, re, collections, math

P = r'D:\Document\tempPrj\74Series-CNN\tools\B01_batch\data\B01_SUPERVISOR_board.json'
d = json.load(open(P, encoding='utf-8'))
comps = {c['des']:c for c in d['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()
def fp_LW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None,None)
def rpad(p):
    pa=p.get('pad') or []
    return max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5

j = next(c for c in d['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP: net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}

Us=[c for c in d['comps'] if c['des'].startswith('U')]
info={}
for c in Us:
    ns=set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ideal=sum(net_y[n] for n in ns)/len(ns) if ns else None
    L,W=fp_LW(c['fp'])
    pys=[p['y']-c['y'] for p in c['pins']]
    pxs=[p['x']-c['x'] for p in c['pins']]
    vh=max(max(y+rpad(p) for y,p in zip(pys,c['pins'])), -min(y-rpad(p) for y,p in zip(pys,c['pins'])))
    hw=max(max(x+rpad(p) for x,p in zip(pxs,c['pins'])), -min(x-rpad(p) for x,p in zip(pxs,c['pins'])))
    info[c['des']]={'x':c['x'],'y':c['y'],'L':L,'W':W,'vh':vh,'hw':hw,'ideal':ideal,'nJ':len(ns)}

print('=== U chip info (sorted by x then y desc) ===')
print(f"{'des':8s} {'x':>7s} {'y':>8s} {'L':>7s} {'vh':>6s} {'hw':>6s} {'ideal':>8s} {'nJ':>3s}")
for c in sorted(Us,key=lambda c:(c['x'],-c['y'])):
    i=info[c['des']]
    print(f"{c['des']:8s} {i['x']:7.1f} {i['y']:8.1f} {i['L']:7.1f} {i['vh']:6.1f} {i['hw']:6.1f} {i['ideal'] if i['ideal'] else 0:8.0f} {i['nJ']:3d}")

cols=collections.defaultdict(list)
for c in Us: cols[round(c['x'])].append(c['des'])
print('\n=== column body gaps (current) ===')
for x in sorted(cols):
    ds=sorted(cols[x],key=lambda d:-info[d]['y'])
    print(f'x={x}:')
    for a,b in zip(ds,ds[1:]):
        g=abs(info[a]['y']-info[b]['y'])-(info[a]['L']+info[b]['L'])/2
        print(f'  {a}({info[a]["y"]:.1f}) <-> {b}({info[b]["y"]:.1f})  bodygap={g:.1f}')

print('\n=== ideal-y sorted order per column (desc ideal y) ===')
for x in sorted(cols):
    ds=sorted(cols[x],key=lambda d:(-(info[d]['ideal'] if info[d]['ideal'] is not None else -999)))
    print(f'x={x}: '+ ' '.join(f'{d}(iy={(info[d]["ideal"] if info[d]["ideal"] is not None else -999):.0f},nJ={info[d]["nJ"]})' for d in ds))

print('\n=== back-side module pad sample (Q at x=3515, R at x=3075/3160) ===')
for pref in ['Q','R','RP']:
    cc=[c for c in d['comps'] if c['des'].startswith(pref)]
    for c in cc[:3]:
        print(f"{c['des']} x={c['x']} y={c['y']} fp={c['fp']}")
        for p in c['pins'][:8]:
            print(f'   pin@{p["x"]:.1f},{p["y"]:.1f} pad={p.get("pad")} net={p.get("net")}')
