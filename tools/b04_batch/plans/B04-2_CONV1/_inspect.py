import json, re
from collections import Counter
B = r'D:\Document\tempPrj\74Series-CNN\tools\B04_batch\data\B04-2_CONV1_board.json'
b = json.load(open(B, encoding='utf-8'))
print('TOP KEYS', list(b.keys()))
cs = b['comps']
print('COMPS', len(cs))
print('TYPES', Counter(re.match(r'[A-Za-z]+', c['des']).group() for c in cs))
print('---- U ----')
for c in cs:
    if not c['des'].startswith('U'):
        continue
    fp = c.get('fp', '')
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp)
    L = float(m.group(1))*1000/25.4 if m else -1
    W = float(m.group(2))*1000/25.4 if m else -1
    ps = c.get('pins', [])
    rs = []
    for p in ps:
        pa = p.get('pad') or []
        rs.append(max(pa[1], pa[2])/2 if len(pa) >= 3 else 31.5)
    dx = [p['x']-c['x'] for p in ps]
    dy = [p['y']-c['y'] for p in ps]
    print(f"{c['des']:7s} x={c['x']:9.3f} y={c['y']:10.3f} rot={c.get('rot'):5} layer={c.get('layer')} "
          f"fp={fp:28s} L={L:7.2f} W={W:6.2f} pins={len(ps):3d} r={sorted(set(round(x,2) for x in rs))} "
          f"dx=[{min(dx):7.1f},{max(dx):7.1f}] dy=[{min(dy):7.1f},{max(dy):7.1f}]")
print('---- OUTLINE ----')
for o in b.get('outline', []):
    print('layer', o.get('layer'), 'polygon', str(o.get('polygon'))[:400])
print('---- SAMPLE COMP KEYS ----')
print(list(cs[0].keys()))
