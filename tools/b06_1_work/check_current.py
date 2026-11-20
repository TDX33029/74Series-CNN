import json, sys
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\tools\b06_1_work')
from padgeom import rot_pads
from clear import shape_of, gap, bbox

POS = json.load(open(r'D:\Document\tempPrj\74Series-CNN\tools\b06_1_work\s11_verify.json', encoding='utf-8'))
PLAN = [[c['d'], c['x'], c['y'], c['r']] for c in POS['chips']]
pads = []
for des, cx, cy, rot in PLAN:
    for n, x, y, poly, pad in rot_pads(des, rot):
        pads.append((des, n, shape_of(pad, cx + x, cy + y)))
for k in range(32):
    for hx in (45, 145):
        pads.append(('J20501', k, shape_of(['ELLIPSE', 63, 63], hx, -70 - 100 * k)))

bad = []
for i in range(len(pads)):
    a = pads[i]; ba = bbox(a[2])
    for j in range(i + 1, len(pads)):
        b = pads[j]; bb = bbox(b[2])
        if ba[0] - bb[2] > 8 or bb[0] - ba[2] > 8: continue
        if ba[1] - bb[3] > 8 or bb[1] - ba[3] > 8: continue
        d = gap(a[2], b[2])
        if d < 6.0:
            bad.append((round(d, 2), a[0], a[1], b[0], b[1]))
bad.sort()
print('violations (<6.0):', len(bad))
for r in bad[:50]: print(r)

edges = {}
for a in pads:
    bb = bbox(a[2])
    if bb[0] < 11.8: edges.setdefault('left', []).append((a[0], a[1], round(bb[0], 2)))
    if bb[2] > 3937 - 11.8: edges.setdefault('right', []).append((a[0], a[1], round(bb[2], 2)))
    if bb[1] > -11.8: edges.setdefault('top', []).append((a[0], a[1], round(bb[1], 2)))
    if bb[3] < -3228.35 + 11.8: edges.setdefault('bottom', []).append((a[0], a[1], round(bb[3], 2)))
print('board edge violations:', {k: len(v) for k, v in edges.items()})
for k, v in edges.items(): print(k, v[:5])

worst = 1e9; worstobj = None
for a in pads:
    if a[0] == 'J20501': continue
    bb = bbox(a[2])
    if bb[2] < 3700: continue
    d = 3767.45 - bb[2]
    if d < worst: worst = d; worstobj = (a[0], a[1], round(bb[2], 1))
print('min chip-to-LED horizontal gap (worst-case y): %.2f %s' % (worst, worstobj))
print('rightmost pad edge: %.2f' % max(bbox(p[2])[2] for p in pads))
