#!/usr/bin/env python3
"""Per-component pad extents (width=x extent, height=y extent; <5 => mm) and column grouping."""
import json, sys, collections

def mil(v):
    v = float(v)
    return v*39.3701 if 0 < v < 5.0 else v

dump = json.load(open(sys.argv[1], encoding='utf-8'))
rows = []
for c in dump['components']:
    pads = c.get('pads') or []
    if not pads: continue
    xs = sorted({round(p['x'],3) for p in pads})
    hx = max(mil(p['width']) for p in pads)/2.0
    hy = max(mil(p['height']) for p in pads)/2.0
    ys = sorted({round(p['y'],3) for p in pads})
    rows.append(dict(des=c['designator'], x=c['x'], y=c['y'], rot=c['rotation'], layer=c['layer'],
                     padcols=xs, ncol=len(xs), hx=hx, hy=hy,
                     yr=(ys[0], ys[-1]), nrow=len(ys), npads=len(pads)))
rows.sort(key=lambda r: (r['x'], r['y']))
print('%-9s %8s %9s %5s %-28s %6s %6s %9s %5s' % ('des','x','y','rot','pad x centers','hx','hy','y range','rows'))
for r in rows:
    pc = ','.join('%.1f' % v for v in r['padcols'])
    print('%-9s %8.2f %9.2f %5.0f %-28s %6.2f %6.2f %9.1f..%-8.1f %5d' % (
        r['des'], r['x'], r['y'], r['rot'], pc, r['hx'], r['hy'], r['yr'][0], r['yr'][1], r['nrow']))

# group into columns by anchor x (tolerance 5 mil) for chips (U*)
colmap = collections.defaultdict(list)
for r in rows:
    if r['des'].startswith('U'):
        key = round(r['x']/5.0)*5
        colmap[key].append(r)
print('\n== chip columns (anchor x) ==')
for k in sorted(colmap):
    g = colmap[k]
    lo = min(min(r['padcols'])-r['hx'] for r in g)
    hi = max(max(r['padcols'])+r['hx'] for r in g)
    print('x~%-8.0f n=%d  span=%.2f..%.2f  width=%.2f  chips=%s' % (
        k, len(g), lo, hi, hi-lo, ','.join(r['des'] for r in sorted(g, key=lambda z: z['y']))))
