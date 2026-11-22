#!/usr/bin/env python3
"""核查板的布局状态:元件坐标分布/是否重叠/LED是否规范。只读离线快照。
用法: python check_placement.py <dump.json>
"""
import sys, json, itertools
from collections import Counter
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

p = sys.argv[1] if len(sys.argv) > 1 else 'tools/route_b01/diag_dumps/B02_TIMING.json'
d = json.load(open(p, encoding='utf-8'))
comps = d['components']
print('===== 布局核查:', p, '=====')
print('元件数=', len(comps), '层数=', d.get('copperLayers'))

def group(c):
    des = c['designator']
    if des.startswith('U'): return 'U(芯片)'
    if des.startswith('LED'): return 'LED'
    if des.startswith('J'): return 'J(排针)'
    if des.startswith('RP'): return 'RP'
    if des.startswith('R'): return 'R'
    if des.startswith('Q'): return 'Q'
    if des.startswith('C'): return 'C'
    return des[0]

g = {}
for c in comps:
    g.setdefault(group(c), []).append(c)

print('\n=== 各类元件坐标范围(x,y mil) ===')
for k, v in sorted(g.items()):
    xs = [float(c['x']) for c in v]; ys = [float(c['y']) for c in v]
    rots = Counter(c.get('rotation', 0) for c in v)
    layers = Counter(c.get('layer') for c in v)
    print('%-12s n=%-4d x=[%.0f,%.0f] y=[%.0f,%.0f] rot=%s layer=%s' %
          (k, len(v), min(xs), max(xs), min(ys), max(ys), dict(rots), dict(layers)))

# 检测所有元件两两 bbox 重叠(本体)
print('\n=== 本体重叠检测(bbox相交>4mil) ===')
ov = []
for a, b in itertools.combinations(comps, 2):
    ba, bb = a.get('bbox'), b.get('bbox')
    if not ba or not bb: continue
    ix = min(ba['maxX'], bb['maxX']) - max(ba['minX'], bb['minX'])
    iy = min(ba['maxY'], bb['maxY']) - max(ba['minY'], bb['minY'])
    if ix > 4 and iy > 4:
        ov.append((a['designator'], b['designator'], round(ix,1), round(iy,1)))
print('本体重叠对数=', len(ov))
for x in ov[:20]: print('  ', x)

# 元件中心重合检测(默认位置特征:大量元件在同一坐标或极小区域)
pts = [(round(float(c['x']),1), round(float(c['y']),1)) for c in comps]
uniq = set(pts)
print('\n元件中心点: 总数=%d 唯一=%d' % (len(pts), len(uniq)))
cc = Counter(pts)
dups = [(k,v) for k,v in cc.items() if v>1]
print('重合中心点(同坐标多元件)=', len(dups), dups[:10])

# x坐标分布(布局良好的板通常x分散在多个列)
xs = sorted(set(round(float(c['x'])) for c in comps))
print('\n不同x坐标数=', len(xs), '样本=', xs[:30])
