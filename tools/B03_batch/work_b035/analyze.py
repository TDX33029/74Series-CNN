#!/usr/bin/env python3
"""离线分析 B03-5_MEMORY：U 芯片几何、排针理想 y、互连。只读，不改任何文件。"""
import json, re, collections, math

BOARD = r'D:\Document\tempPrj\74Series-CNN\tools\B03_batch\data\B03-5_MEMORY_board.json'
dump = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in dump['comps']}
SKIP = {'GND','VCC','+5V','+VLED','VLED','+3V3','GNDA','GNDD'}
def norm(n): return (n or '').upper()

def fp_LW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None,None)

print('=== 顶层键 ===', list(dump.keys()))
print('器件总数', len(dump['comps']), 'allPads', len(dump.get('allPads',[])))
print('outline', dump.get('outline'))

# outline
for o in dump.get('outline', []):
    poly = o.get('polygon')
    if poly and poly[0]=='R':
        print('板框 R:', poly)

# U chips
us = sorted([c for c in dump['comps'] if c['des'].startswith('U')], key=lambda c:c['x'])
print('\n=== U 芯片 ===')
for c in us:
    L,W = fp_LW(c['fp'])
    pa_sizes = [ (p.get('pad') or [None,0,0])[1:] for p in c['pins'] ]
    print(f"{c['des']:6s} x={c['x']:7.1f} y={c['y']:8.1f} rot={c.get('rot')} layer={c.get('layer')} fp={c['fp']} L={L:.1f} W={W:.1f} pins={len(c['pins'])}")

# J net -> y
j = next(c for c in dump['comps'] if c['des'].startswith('J'))
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:
        net_y[p['net']].append(p['y'])
net_y = {n:sum(v)/len(v) for n,v in net_y.items()}

print('\n=== 每片 U 的排针理想 y / 连接数 / 连接网络 ===')
for c in us:
    ns = sorted(set(p['net'] for p in c['pins'] if p['net'] in net_y))
    ideal = sum(net_y[n] for n in ns)/len(ns) if ns else None
    print(f"{c['des']:6s} x={c['x']:.0f} y={c['y']:.0f} ideal_y={ideal:.0f} n={len(ns)}" if ideal else f"{c['des']} no jnet")
    # print nets
    for n in ns:
        print(f"        {net_y[n]:8.0f}  {n}")

# U-U connections
uw = collections.Counter()
net2u = collections.defaultdict(set)
for c in us:
    for p in c['pins']:
        if p['net'] and norm(p['net']) not in SKIP:
            net2u[p['net']].add(c['des'])
print('\n=== U-U 强连接 (共享网络, >=2) ===')
for n,ds in sorted(net2u.items()):
    if len(ds)>=2:
        print(f"  {n[:55]:55s} {sorted(ds)}")

# pad geometry per U: half-width x (HW), half-height y (VH) about center
def pad_ext(c):
    xs=[];ys=[]
    for p in c['pins']:
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        xs += [p['x']-r-c['x'], p['x']+r-c['x']]
        ys += [p['y']-r-c['y'], p['y']+r-c['y']]
    return max(max(xs),-min(xs)), max(max(ys),-min(ys))
print('\n=== U 焊盘半宽HW/半高VH / 本体半长 ===')
for c in us:
    L,W = fp_LW(c['fp'])
    hw,vh = pad_ext(c)
    print(f"{c['des']:6s} HW={hw:6.1f} VH={vh:6.1f} bodyL/2={L/2:6.1f} bodyW/2={W/2:6.1f}")

# pad radius samples for U
print('\n=== U pad 样本 ===')
for c in us[:2]:
    for p in c['pins'][:4]:
        print(c['des'], p)
