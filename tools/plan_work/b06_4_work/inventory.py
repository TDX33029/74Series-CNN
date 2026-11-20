# -*- coding: utf-8 -*-
"""Inventory analysis for B06-4_CONV2 board data package."""
import json, math, sys, collections

BD = r"D:\Document\tempPrj\74Series-CNN\tools\plan_work\data\B06-4_CONV2_board.json"

d = json.load(open(BD, encoding='utf-8'))
print('keys:', list(d.keys()))
print('uuid:', d.get('uuid'), 'board:', d.get('board'))
out = d['outline'][0]['poly']
print('outline poly:', out)

comps = d['comps']
print('total comps:', len(comps), 'total pads:', sum(len(c['pins']) for c in comps))

# prefix census
pref = collections.Counter()
for c in comps:
    p = ''.join(ch for ch in c['des'] if ch.isalpha())
    pref[p] += 1
print('prefix census:', dict(pref))

# J headers
for c in comps:
    if c['des'].startswith('J'):
        xs = [p['x'] for p in c['pins']]; ys = [p['y'] for p in c['pins']]
        print('J', c['des'], 'origin', c['x'], c['y'], 'rot', c['rot'], 'layer', c['layer'],
              'fp', c['fp'], 'pads', len(c['pins']),
              'padx[%.1f,%.1f] pady[%.1f,%.1f]' % (min(xs), max(xs), min(ys), max(ys)))

# all non-J comps current extent
nj = [c for c in comps if not c['des'].startswith('J')]
print('\nnon-J comps:', len(nj))
allx = [p['x'] for c in nj for p in c['pins']]
ally = [p['y'] for c in nj for p in c['pins']]
print('non-J pad extent x[%.1f,%.1f] y[%.1f,%.1f]' % (min(allx), max(allx), min(ally), max(ally)))

# footprint census with per-fp pad geometry (relative to origin, rot normalized)
fpinfo = collections.defaultdict(lambda: {'n': 0, 'dess': [], 'halfspan': 0, 'halflen': 0, 'padmax': 0, 'shapes': collections.Counter()})
for c in comps:
    if c['des'].startswith('J'):
        continue
    fp = c['fp']
    fi = fpinfo[fp]
    fi['n'] += 1
    fi['dess'].append(c['des'])
    dx = [p['x'] - c['x'] for p in c['pins']]
    dy = [p['y'] - c['y'] for p in c['pins']]
    wmax = max(p['pad'][1] for p in c['pins'])
    hmax = max(p['pad'][2] for p in c['pins'])
    for p in c['pins']:
        fi['shapes'][(p['pad'][0], p['pad'][1], p['pad'][2])] += 1
    # after rot=90 (assuming orig rot may vary), use rotation matrix on rel coords
    delta = 90 - c['rot']
    r = math.radians(delta)
    coss, sinn = math.cos(r), math.sin(r)
    rx = [dxv * coss + dyv * sinn for dxv, dyv in zip(dx, dy)]
    ry = [-dxv * sinn + dyv * coss for dxv, dyv in zip(dx, dy)]
    fi['halfspan'] = max(fi['halfspan'], (max(rx) - min(rx)) / 2)
    fi['halflen'] = max(fi['halflen'], (max(ry) - min(ry)) / 2)
    fi['padmax'] = max(fi['padmax'], max(wmax, hmax))

print('\nFootprint census (non-J), geometry after rot->90:')
for fp, fi in sorted(fpinfo.items()):
    print('%-42s n=%2d halfspan=%.1f halflen=%.1f padmax=%.1f shapes=%s' % (
        fp, fi['n'], fi['halfspan'], fi['halflen'], fi['padmax'], dict(fi['shapes'])))
    print('    dess:', ' '.join(fi['dess']))
