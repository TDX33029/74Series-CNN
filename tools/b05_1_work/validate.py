"""Validate placed geometry: pads in board, TH-TH clearance, SMD-TH >= 88."""
import json, math, sys

a = json.load(open(r'D:\Document\tempPrj\74Series-CNN\tools\b05_1_work\s02_pads_a3.json', encoding='utf-8'))
b = json.load(open(r'D:\Document\tempPrj\74Series-CNN\tools\b05_1_work\s02_pads_b3.json', encoding='utf-8'))
COMPS = a['comps'] + b['comps']
BOARD_W, BOARD_H = 3937.0079, 3228.3465
EDGE = 11.8

def rect(p):
    w, h = p['pad'][1], p['pad'][2]
    return (p['x'] - w / 2, p['y'] - h / 2, p['x'] + w / 2, p['y'] + h / 2)

def rect_dist(r1, r2):
    dx = max(r1[0] - r2[2], r2[0] - r1[2], 0.0)
    dy = max(r1[1] - r2[3], r2[1] - r1[3], 0.0)
    return math.hypot(dx, dy)

def centre_dist(p1, p2):
    return math.hypot(p1['x'] - p2['x'], p1['y'] - p2['y'])

pads = []
for c in COMPS:
    for p in (c['pins'] or []):
        pads.append(dict(des=c['d'], n=p['n'], x=p['x'], y=p['y'], pad=p['pad'], l=p['l'], r=rect(p)))

print('total pads', len(pads))
# 1. board edge
bad = []
for p in pads:
    if p['r'][0] < EDGE - 1e-6 or p['r'][2] > BOARD_W - EDGE + 1e-6:
        bad.append(('X', p['des'], p['n'], p['r']))
    if p['r'][1] < -BOARD_H + EDGE - 1e-6 or p['r'][3] > -EDGE + 1e-6:
        bad.append(('Y', p['des'], p['n'], p['r']))
print('board-edge violations:', len(bad))
for x in bad[:20]:
    print('   ', x)

# 2. clearance between pads of different components (all TH front + SMD)
worst = []
for i in range(len(pads)):
    pi = pads[i]
    for j in range(i + 1, len(pads)):
        pj = pads[j]
        if pi['des'] == pj['des']:
            continue
        d = rect_dist(pi['r'], pj['r'])
        worst.append((d, pi['des'], pi['n'], pj['des'], pj['n']))
worst.sort()
print('\nclosest 15 pad pairs (edge distance, mil):')
for w in worst[:15]:
    print('   %7.2f  %s.%s <-> %s.%s' % w)

# 3. SMD (layer != 12) to TH (layer 12) centre distance
smd = [p for p in pads if p['l'] != 12]
th = [p for p in pads if p['l'] == 12]
print('\nSMD pads', len(smd), 'TH pads', len(th))
viol = []
mind = 1e9
for s in smd:
    for t in th:
        d = centre_dist(s, t)
        mind = min(mind, d)
        if d < 88:
            viol.append((d, s['des'], s['n'], t['des'], t['n']))
viol.sort()
print('SMD-TH < 88 count:', len(viol), ' min:', round(mind, 2) if smd else 'n/a')
for v in viol[:10]:
    print('   %.2f %s.%s <-> %s.%s' % v)
