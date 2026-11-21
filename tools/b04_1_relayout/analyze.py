#!/usr/bin/env python3
"""Analyze B04-1_CONV1 current placement: detect PHYSICAL BODY overlaps using
external silkscreen/package bboxes (which DRC does NOT check), plus pad-clearance
and board-outline checks for reference.

Usage: python analyze.py <current_dump.json> [adjusted.json]
"""
import json, sys, collections

def rect(c):
    b = c.get('bbox')
    if not b: return None
    return (b['minX'], b['minY'], b['maxX'], b['maxY'])

def inter_area(a, b):
    x = min(a[2], b[2]) - max(a[0], b[0])
    y = min(a[3], b[3]) - max(a[1], b[1])
    if x <= 0 or y <= 0: return 0.0
    return x * y

def pad_span(c):
    xs=[p['x'] for p in c['pins']]; ys=[p['y'] for p in c['pins']]
    if not xs: return None
    return (min(xs),min(ys),max(xs),max(ys))

def main():
    data = json.load(open(sys.argv[1], 'r', encoding='utf-8'))
    comps = data['comps']
    by = collections.defaultdict(list)
    for c in comps:
        pre = ''.join(ch for ch in c['des'] if ch.isalpha())
        by[pre].append(c)
    print('=== 器件分类 ===')
    for pre in sorted(by):
        print(f'  {pre:6s}: {len(by[pre])}')

    U = [c for c in comps if c['des'].startswith('U')]
    print(f'\n=== 芯片 U 数量: {len(U)} ===')
    # silkscreen bbox sizes
    sizes = collections.Counter()
    for c in U:
        r = rect(c)
        if r: sizes[(round(r[2]-r[0]), round(r[3]-r[1]))] += 1
    print('丝印/封装外框尺寸分布 (w x h):')
    for (w,h),n in sorted(sizes.items()):
        print(f'  {w} x {h}: {n} 片')

    # pairwise body overlaps among U
    print('\n=== 芯片丝印外框重叠 (面积>1 mil^2) ===')
    ov = []
    for i in range(len(U)):
        for j in range(i+1, len(U)):
            a, b = rect(U[i]), rect(U[j])
            if not a or not b: continue
            ar = inter_area(a,b)
            if ar > 1:
                ov.append((ar, U[i]['des'], U[j]['des'], a, b))
    ov.sort(reverse=True)
    if not ov:
        print('  无重叠')
    for ar,d1,d2,a,b in ov:
        ox = min(a[2],b[2])-max(a[0],b[0]); oy=min(a[3],b[3])-max(a[1],b[1])
        print(f'  {d1:8s} <-> {d2:8s}  重叠={ox:.0f}x{oy:.0f}mil 面积={ar:.0f}')

    # pad center distance / edge clearance among U (DRC proxy)
    print('\n=== 芯片焊盘最小边缘间隙 (<6mil 视为 DRC 风险) ===')
    PD = 63.0  # approx pad dia, refined below from pad[]
    def pdiag(c):
        ds=[]
        for p in c['pins']:
            pa=p.get('pad') or []
            if len(pa)>=3: ds.append(max(pa[1],pa[2]))
        return max(ds) if ds else PD
    risky=[]
    for i in range(len(U)):
        for j in range(i+1, len(U)):
            mind=1e9
            for pa in U[i]['pins']:
                for pb in U[j]['pins']:
                    d=((pa['x']-pb['x'])**2+(pa['y']-pb['y'])**2)**0.5
                    mind=min(mind,d)
            need=(pdiag(U[i])+pdiag(U[j]))/2+6
            gap=mind-(pdiag(U[i])+pdiag(U[j]))/2
            if gap<6:
                risky.append((gap,U[i]['des'],U[j]['des'],mind,need))
    risky.sort()
    if not risky: print('  无焊盘间隙风险')
    for gap,d1,d2,mind,need in risky[:30]:
        print(f'  {d1:8s} <-> {d2:8s}  中心距={mind:.1f} 边缘间隙={gap:.1f} 需>={need- (pdiag(next(c for c in U if c["des"]==d1))+pdiag(next(c for c in U if c["des"]==d2)))/2:.0f}+6')

    # board outline
    print('\n=== 板框/排针参考 ===')
    for o in data['outline']:
        print('  outline layer',o['layer'],o['polygon'])
    pads=data['allPads']
    xs=[p['x'] for p in pads]; ys=[p['y'] for p in pads]
    print(f'  全部焊盘范围 x[{min(xs):.0f},{max(xs):.0f}] y[{min(ys):.0f},{max(ys):.0f}]')

if __name__=='__main__':
    main()
