# -*- coding: utf-8 -*-
"""Raw pin geometry + rotation audit for B06-4_CONV2."""
import json, math, collections

BD = r"D:\Document\tempPrj\74Series-CNN\tools\plan_work\data\B06-4_CONV2_board.json"
d = json.load(open(BD, encoding='utf-8'))
comps = d['comps']

# 1. original rots census
rc = collections.Counter((c['fp'].split('_')[0], c['rot'], c['layer']) for c in comps if not c['des'].startswith('J'))
print('orig (fptype, rot, layer) census:')
for k, v in sorted(rc.items()):
    print('  ', k, v)

# 2. err pins?
nerr = sum(1 for c in comps for p in c['pins'] if p.get('__err'))
print('pins with __err:', nerr)

# 3. representative raw pins
for des in ['U8016', 'U8019', 'U8137', 'U8007', 'U8008', 'U8134', 'U8135', 'U8148', 'U8132', 'U15012', 'U8142', 'Q6001', 'R6001', 'R1', 'RP1', 'LEDP1', 'LED_DATA0']:
    c = next(x for x in comps if x['des'] == des)
    pins = sorted(c['pins'], key=lambda p: (p['x'], p['y']))
    xs = [p['x'] - c['x'] for p in pins]; ys = [p['y'] - c['y'] for p in pins]
    print('\n%s fp=%s rot=%s layer=%s origin=(%s,%s)' % (des, c['fp'], c['rot'], c['layer'], c['x'], c['y']))
    print('  rel x[%s,%s] y[%s,%s]  padrots=%s' % (min(xs), max(xs), min(ys), max(ys),
          sorted(set(p.get('rot', 0) for p in pins))))
    print('  pins:', [(p['n'], round(p['x'] - c['x'], 1), round(p['y'] - c['y'], 1), p['pad'], p.get('rot', 0)) for p in pins][:8], '...' if len(pins) > 8 else '')

# 4. LED pad layout at rot0
for des in ['LED_DATA0', 'LEDP1']:
    c = next(x for x in comps if x['des'] == des)
    print('\nLED', des, 'rot', c['rot'], [(p['n'], p['x'] - c['x'], p['y'] - c['y'], p['pad'], p.get('rot', 0)) for p in c['pins']])

# 5. Q/R/ R0402 detail
for des in ['Q6001', 'R6001', 'R1', 'RP1']:
    c = next(x for x in comps if x['des'] == des)
    print('\n', des, c['fp'], 'rot', c['rot'], [(p['n'], p['x'] - c['x'], p['y'] - c['y'], p['pad'], p.get('rot', 0)) for p in c['pins']])
