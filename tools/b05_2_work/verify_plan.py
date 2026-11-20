import json, math, sys
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\tools\b05_2_work')
from geom import BY

plan = json.load(open('chip_plan.json', encoding='utf-8'))['plan']

def pads_at(des, x, y, rot):
    """absolute pad centres with conservative radius (max dim/2)."""
    c = BY[des]; out = []
    cx, cy = c['x'], c['y']
    for p in c['pins']:
        ox, oy = p['x'] - cx, p['y'] - cy
        if rot == 90:
            ox, oy = -oy, ox
        elif rot == 180:
            ox, oy = -ox, -oy
        r = max(p['pad'][1], p['pad'][2]) / 2.0
        out.append((x + ox, y + oy, r, des, p['n'], p['net']))
    return out

allp = []
for des, x, y, rot in plan:
    allp += pads_at(des, x, y, rot)
# header pads too
for p in BY['J20402']['pins']:
    allp.append((p['x'], p['y'], max(p['pad'][1], p['pad'][2])/2.0, 'J20402', p['n'], p['net']))

bad = []
for i in range(len(allp)):
    for j in range(i+1, len(allp)):
        a, b = allp[i], allp[j]
        if a[3] == b[3]:
            continue
        d = math.hypot(a[0]-b[0], a[1]-b[1]) - a[2] - b[2]
        if d < 6.0:
            bad.append((round(d,2), a[3]+'_'+a[4], b[3]+'_'+b[4], round(a[0],1), round(a[1],1)))
bad.sort()
print('pad-pair violations (<6 mil edge gap):', len(bad))
for b in bad[:15]: print('  ', b)

# board outline check
minx = min(p[0]-p[2] for p in allp); maxx = max(p[0]+p[2] for p in allp)
miny = min(p[1]-p[2] for p in allp); maxy = max(p[1]+p[2] for p in allp)
print('pad extent x[%.1f, %.1f] y[%.1f, %.1f]' % (minx, maxx, miny, maxy))
print('edge margins: L %.1f R %.1f T %.1f B %.1f' % (minx, 3937.0079-maxx, -maxy, 3228.3465+miny))
# column-to-column diagonal min distance
print('chips:', len(plan))
