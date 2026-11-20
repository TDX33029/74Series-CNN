import json, math
from collections import defaultdict

D = r'D:\Document\tempPrj\74Series-CNN\tools\plan_work\data\B06-2_board.json'
d = json.load(open(D, encoding='utf-8'))
comps = d['comps']

def rot_xy(dx, dy, deg):
    r = math.radians(deg); c = math.cos(r); s = math.sin(r)
    return (dx*c + dy*s, -dx*s + dy*c)

def pad_bbox(w, h, deg):
    dd = abs(((deg % 180) + 180) % 180)
    return (w, h) if (dd < 45 or dd > 135) else (h, w)

# 1) J header pins
J = [c for c in comps if c['des'].startswith('J')][0]
jxs = sorted(set(round(p['x'],1) for p in J['pins']))
jys = [p['y'] for p in J['pins']]
print('J20502: pos', J['x'], J['y'], 'rot', J['rot'], 'pad-cols x:', jxs, 'y range', min(jys), max(jys))
jpads = defaultdict(list)
for p in J['pins']:
    jpads[p['x']].append(p)
for x in jxs:
    ps = jpads[x]
    print('  col x=%s n=%d y[%s..%s] pads=%s' % (x, len(ps), min(q['y'] for q in ps), max(q['y'] for q in ps), sorted(set(tuple(q['pad'][:3]) for q in ps))))

# 2) per-footprint-type geometry at native rot
print()
groups = defaultdict(list)
for c in comps:
    if c['des'].startswith('J'): continue
    groups[(c['fp'], c['rot'])].append(c['des'])
for (fp, rot), dess in sorted(groups.items()):
    c0 = [c for c in comps if c['des'] == dess[0]][0]
    pins = c0['pins']
    rel = [(p['x']-c0['x'], p['y']-c0['y'], p['pad'], p.get('rot',0)) for p in pins]
    xs = [r[0] for r in rel]; ys = [r[1] for r in rel]
    print('%s rot=%s n=%d sample=%s' % (fp, rot, len(dess), dess[0]))
    print('   rel x[%+.1f..%+.1f] y[%+.1f..%+.1f]' % (min(xs), max(xs), min(ys), max(ys)))
    # pad extents at chip rot 0 and 90
    for chiprot in (0, 90):
        hws=[]; hhs=[]
        for (rx, ry, pad, prot) in rel:
            w,h = pad[1], pad[2]
            dx, dy = rot_xy(rx, ry, chiprot) if chiprot else (rx, ry)
            pw, ph = pad_bbox(w, h, prot + chiprot)
            hws.append(dx + pw/2 - (min(xs) if False else 0)); hhs.append(dy + ph/2)
        # simpler: world extents of pads relative to origin
        wxs=[]; wys=[]
        for (rx, ry, pad, prot) in rel:
            w,h = pad[1], pad[2]
            dx, dy = rot_xy(rx, ry, chiprot) if chiprot else (rx, ry)
            pw, ph = pad_bbox(w, h, prot + chiprot)
            wxs += [dx-pw/2, dx+pw/2]; wys += [dy-ph/2, dy+ph/2]
        print('   @chiprot%d: pad world x[%+.1f..%+.1f] y[%+.1f..%+.1f]  halfpitch_x=%.1f halfpitch_y=%.1f'
              % (chiprot, min(wxs), max(wxs), min(wys), max(wys), max(wxs), max(wys)))
    print('   pads:', sorted(set(tuple(r[2][:3]) for r in rel)), 'pinrots:', sorted(set(r[3] for r in rel)))
    if fp.startswith('LED') or fp.startswith('SOT') or fp.startswith('R0402'):
        for (rx, ry, pad, prot) in sorted(rel): print('     pin rel', round(rx,1), round(ry,1), pad, 'rot', prot)
