#!/usr/bin/env python3
"""Analyze pad-bbox gaps per component pair and list colliding pairs (offline)."""
import json, re, sys, collections

dumpf = sys.argv[1]
d = json.load(open(dumpf, encoding='utf-8'))
comps = d['components']

def pad_box(p):
    # pad x,y is center; shape is [type, w, h] with w,h in mil
    sh = p.get('shape') or []
    w = h = 0.0
    if len(sh) >= 3:
        try:
            w = float(sh[1]); h = float(sh[2])
        except Exception:
            w = p.get('width') or 0; h = p.get('height') or 0
    if not w or not h:
        w = p.get('width') or 0; h = p.get('height') or 0
    return (p['x']-w/2.0, p['y']-h/2.0, p['x']+w/2.0, p['y']+h/2.0, w, h)

info = {}
for c in comps:
    pads = c.get('pads') or []
    boxes = []
    for p in pads:
        bb = pad_box(p)
        boxes.append((p, bb))
    if boxes:
        minx = min(b[1][0] for b in boxes); maxx = max(b[1][2] for b in boxes)
        miny = min(b[1][1] for b in boxes); maxy = max(b[1][3] for b in boxes)
    else:
        bb = c['bbox']; minx, miny, maxx, maxy = bb['minX'], bb['minY'], bb['maxX'], bb['maxY']
    info[c['designator']] = dict(c=c, pads=boxes, padbbox=(minx,miny,maxx,maxy),
                                 bodybbox=(c['bbox']['minX'],c['bbox']['minY'],c['bbox']['maxX'],c['bbox']['maxY']),
                                 x=c['x'], y=c['y'], rot=c['rotation'], layer=c['layer'],
                                 pid=c['primitiveId'], n=len(pads))

print('== components: %d ==' % len(info))
for des in sorted(info):
    i = info[des]
    pb = i['padbbox']; bb = i['bodybbox']
    print('%-8s x=%8.2f y=%9.2f rot=%6.1f L%d pads=%2d padbox=[%8.2f,%9.2f .. %8.2f,%9.2f] w=%6.2f h=%7.2f' % (
        des, i['x'], i['y'], i['rot'], i['layer'], i['n'], pb[0], pb[1], pb[2], pb[3], pb[2]-pb[0], pb[3]-pb[1]))

# pair collision scan: exact pad-pad rect distance (axis aligned boxes, conservative)
def rect_gap(a, b):
    dx = max(a[0]-b[2], b[0]-a[2])
    dy = max(a[1]-b[3], b[1]-a[3])
    if dx < 0 and dy < 0:
        return -min(-dx, -dy), 'overlap'
    if dx < 0: return dy, 'y'
    if dy < 0: return dx, 'x'
    return (dx*dx+dy*dy)**0.5, 'diag'

MIN_GAP = 6.0  # mil required clearance ~5.98
pairs = []
des_list = sorted(info)
for i in range(len(des_list)):
    for j in range(i+1, len(des_list)):
        A, B = info[des_list[i]], info[des_list[j]]
        # quick bbox reject
        pa, pb = A['padbbox'], B['padbbox']
        if pa[0]-pb[2] > MIN_GAP or pb[0]-pa[2] > MIN_GAP or pa[1]-pb[3] > MIN_GAP or pb[1]-pa[3] > MIN_GAP:
            continue
        worst = None
        for p1, b1 in A['pads']:
            for p2, b2 in B['pads']:
                g, axis = rect_gap(b1, b2)
                if worst is None or g < worst[0]:
                    worst = (g, axis, p1.get('padNumber'), p2.get('padNumber'), p1.get('net'), p2.get('net'))
        if worst and worst[0] < MIN_GAP:
            pairs.append((worst[0], des_list[i], des_list[j], worst))

pairs.sort()
print('\n== pairs with pad-rect gap < %.2f mil: %d ==' % (MIN_GAP, len(pairs)))
for g, a, b, w in pairs:
    print('gap=%7.3f axis=%-6s %s<->%s pads %s/%s nets %s / %s' % (g, w[1], a, b, w[2], w[3], w[4], w[5]))
