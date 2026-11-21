#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, collections, re, math, sys

BOARD = sys.argv[1] if len(sys.argv) > 1 else r'tools/B06_batch/data/B06-4_CONV2_board.json'
board = json.load(open(BOARD, encoding='utf-8'))
comps = board['comps']
print('=== top keys ===', list(board.keys()))
print('=== outline ===')
for o in board.get('outline', []):
    print('  layer=', o.get('layer'), 'polygon=', o.get('polygon'))

# 分类计数
cnt = collections.Counter()
for c in comps:
    d = c['des']
    if d.startswith('LED'): k = 'LED'
    elif d.startswith('J'): k = 'J'
    elif d.startswith('U'): k = 'U'
    elif d.startswith('Q'): k = 'Q'
    elif d.startswith('RP'): k = 'RP'
    elif d.startswith('R'): k = 'R'
    else: k = 'OTHER:' + d[:3]
    cnt[k] += 1
print('=== 分类计数 ===', dict(cnt), '总数', len(comps))
print('=== allPads ===', len(board.get('allPads', [])))

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

def pad_hw(c):
    xs=[]
    for p in c['pins']:
        pa=p.get('pad') or []; r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        xs += [p['x']-r-c['x'], p['x']+r-c['x']]
    return max(max(xs), -min(xs)) if xs else 0
def pad_vh(c):
    ys=[]
    for p in c['pins']:
        pa=p.get('pad') or []; r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        ys += [p['y']-r-c['y'], p['y']+r-c['y']]
    return max(max(ys), -min(ys)) if ys else 0

# 层分布
lc = collections.Counter(c.get('layer') for c in comps)
print('=== 层分布 ===', dict(lc))

# 背面 layer2 器件 x 范围
lay2 = [c for c in comps if c.get('layer') == 2]
if lay2:
    xs2 = [c['x'] for c in lay2]; ys2=[c['y'] for c in lay2]
    print(f'=== layer2 器件 {len(lay2)} 个 x[{min(xs2):.0f},{max(xs2):.0f}] y[{min(ys2):.0f},{max(ys2):.0f}] ===')
    pref = collections.Counter(c['des'][:2] for c in lay2)
    print('   layer2 前缀:', dict(pref))

# 排针网络 y
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n): return (n or '').upper()
j = next(c for c in comps if c['des'].startswith('J'))
print(f'=== J === {j["des"]} x={j["x"]} y={j["y"]} rot={j["rot"]} layer={j["layer"]} fp={j["fp"]} pins={len(j["pins"])}')
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:
        net_y[p['net']].append(p['y'])
net_y = {n: sum(v)/len(v) for n,v in net_y.items()}
print('   J 非电源网络数:', len(net_y))

# U 详情
us = [c for c in comps if c['des'].startswith('U')]
print(f'=== U 共 {len(us)} 片 ===')
hdr = f'{"des":9s} {"x":>7s} {"y":>8s} {"rot":>4s} {"L":>6s} {"W":>6s} {"hw":>6s} {"vh":>6s} {"npin":>4s} {"ideal":>8s} fp'
print(hdr)
udata = {}
for c in sorted(us, key=lambda c:(c['x'], -c['y'])):
    L,W = fpLW(c['fp']); hw=pad_hw(c); vh=pad_vh(c)
    ns = set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ideal = sum(net_y[n] for n in ns)/len(ns) if ns else None
    udata[c['des']] = dict(x=c['x'],y=c['y'],rot=c['rot'],layer=c.get('layer'),L=L,W=W,hw=hw,vh=vh,
                           npin=len(ns),ideal=ideal,fp=c['fp'])
    print(f'{c["des"]:9s} {c["x"]:7.0f} {c["y"]:8.1f} {c["rot"]:4.0f} {L:6.1f} {W or 0:6.1f} {hw:6.1f} {vh:6.1f} {len(ns):4d} {(ideal if ideal is not None else 0):8.0f} {c["fp"]}')

# 列分组
col = collections.defaultdict(list)
for d,v in udata.items(): col[round(v['x'])].append(d)
print('=== U 列分组 (x: 数量) ===')
for x in sorted(col): print(f'  x={x}: {len(col[x])} 片')

# 每列相邻本体间隙（按 y 降序）
print('=== 每列相邻本体间隙(原板) ===')
for x in sorted(col):
    ds = sorted(col[x], key=lambda d:-udata[d]['y'])
    g=[]
    for i in range(len(ds)-1):
        a,b=ds[i],ds[i+1]
        gap = udata[a]['y']-udata[b]['y'] - (udata[a]['L']+udata[b]['L'])/2
        g.append(f'{a}/{b}={gap:.1f}')
    print(f'  x={x}: '+' '.join(g))

# 每列本体总长与容量
print('=== 每列本体总长 / 容量 ===')
for x in sorted(col):
    ds=col[x]; s=sum(udata[d]['L'] for d in ds)
    print(f'  x={x}: n={len(ds)} sumL={s:.0f}  理论12mil余量={(3216-s)/max(len(ds)-1,1):.1f}')

# 跨列焊盘 x 重叠检查（列间距 vs 半宽和）
xs = sorted(col)
print('=== 相邻列 列间距 vs 半宽和(最大) ===')
for i in range(len(xs)-1):
    x1,x2=xs[i],xs[i+1]
    mhw = max(udata[d]['hw'] for d in col[x1]) + max(udata[d]['hw'] for d in col[x2])
    print(f'  x{x1}->x{x2} 间距={x2-x1} 最大半宽和={mhw:.0f} {"需y错开" if (x2-x1)<mhw+6 else "x足够"}')

# U 与固定对象层
print('=== U 的 layer 分布 ===', dict(collections.Counter(v['layer'] for v in udata.values())))
