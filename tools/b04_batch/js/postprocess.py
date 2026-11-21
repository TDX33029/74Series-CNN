#!/usr/bin/env python3
"""Post-process exported board JSON: add fixed LED/Q/R coords + meta summary.
Usage: python -I postprocess.py <board_name>
"""
import json, re, sys, os

BOARD = sys.argv[1]
BASE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))  # tools/b04_batch
DATA = os.path.join(BASE, 'data')
path = os.path.join(DATA, BOARD + '_board.json')

with open(path, encoding='utf-8') as f:
    d = json.load(f)

comps = d.get('comps', [])

# ---- fixed LED / Q / R (and RP resistor networks) records ----
def cat(des):
    s = (des or '').upper()
    if s.startswith('LED'):
        return 'LED'
    if re.match(r'^Q\d', s):
        return 'Q'
    if re.match(r'^RP', s):
        return 'R'
    if re.match(r'^R\d', s):
        return 'R'
    return None

fixed = []
for c in comps:
    k = cat(c.get('des'))
    if k:
        fixed.append({
            'des': c.get('des'), 'cat': k,
            'x': c.get('x'), 'y': c.get('y'),
            'rot': c.get('rot'), 'layer': c.get('layer'),
        })
d['fixed'] = fixed

# ---- component counts by prefix ----
def pfx(des):
    m = re.match(r'^([A-Za-z]+)', des or '')
    return m.group(1).upper() if m else '?'
counts = {}
for c in comps:
    p = pfx(c.get('des'))
    counts[p] = counts.get(p, 0) + 1
d['counts'] = counts

# ---- outline / board size / coordinate system ----
polys = d.get('outline', [])
poly_repr = None
xmin = ymin = xmax = ymax = None
for o in polys:
    poly = o.get('polygon')
    if not poly or not isinstance(poly, list):
        continue
    poly_repr = poly
    nums = [v for v in poly[1:] if isinstance(v, (int, float))]
    # polygon R format: [R, x1, y1, x2, y2, 0, 0]
    if len(nums) >= 4:
        xs = nums[0::2]
        ys = nums[1::2]
        cxmin, cxmax = min(xs), max(xs)
        cymin, cymax = min(ys), max(ys)
        xmin = cxmin if xmin is None else min(xmin, cxmin)
        xmax = cxmax if xmax is None else max(xmax, cxmax)
        ymin = cymin if ymin is None else min(ymin, cymin)
        ymax = cymax if ymax is None else max(ymax, cymax)

size = None
if None not in (xmin, xmax, ymin, ymax):
    size = {'xmin': xmin, 'xmax': xmax, 'ymin': ymin, 'ymax': ymax,
            'width': round(xmax - xmin, 2), 'height': round(ymax - ymin, 2)}

# pin-header (J*) info
jheaders = [{'des': c.get('des'), 'x': c.get('x'), 'y': c.get('y'),
             'rot': c.get('rot'), 'layer': c.get('layer'),
             'npins': len(c.get('pins', []))}
            for c in comps if pfx(c.get('des')) == 'J']

pin_y = [p.get('y') for p in d.get('allPads', []) if isinstance(p.get('y'), (int, float))]
comp_y = [c.get('y') for c in comps if isinstance(c.get('y'), (int, float))]
all_y = pin_y + comp_y
y_dir = None
coord_y_range = None
if all_y:
    ay_min, ay_max = min(all_y), max(all_y)
    coord_y_range = {'min': ay_min, 'max': ay_max}
    # Outline polygon encodes height as a positive magnitude (e.g. ['R',0,0,W,H,0,0]),
    # so direction must be judged from real pad/component coordinates. B-series boards
    # have their top edge near y=0 and extend downward into negative y.
    if ay_min < -100 and ay_max <= 100:
        y_dir = 'y down is NEGATIVE (y decreases downward; board top near y=0)'
    elif ay_max > 100 and ay_min >= -100:
        y_dir = 'y down is POSITIVE (y increases downward; board top near y=0)'
    else:
        y_dir = 'y down direction UNCLEAR (coord y range %s..%s)' % (ay_min, ay_max)

d['meta'] = {
    'board': BOARD,
    'uuid': d.get('doc', {}).get('uuid'),
    'outline_polygon': poly_repr,
    'board_size': size,
    'coord_y_range': coord_y_range,
    'y_direction': y_dir,
    'pin_headers': jheaders,
    'n_comps': len(comps),
    'n_pads': d.get('nPads'),
    'n_fixed': len(fixed),
    'counts': counts,
    'pin_field_check': {
        'has_padNumber': all('padNumber' in p for c in comps for p in c.get('pins', [])),
        'has_rotation': all('rotation' in p for c in comps for p in c.get('pins', [])),
        'has_net': all('net' in p for c in comps for p in c.get('pins', [])),
    },
}

with open(path, 'w', encoding='utf-8') as f:
    json.dump(d, f, ensure_ascii=False, indent=1)

print(BOARD, 'OK: fixed=', len(fixed), 'counts=', counts, 'size=', size, 'ydir=', y_dir,
      'pincheck=', d['meta']['pin_field_check'])
