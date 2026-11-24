#!/usr/bin/env python3
"""B06-2 live layout analysis: body overlap, pad overlap, outline, pin/net inventory.
Usage: python -I analyze.py <live_dump.json> <old_board.json> [out.json]
"""
import json, re, sys
from itertools import combinations

def fp_LW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1))*1000/25.4, float(m.group(2))*1000/25.4) if m else (None, None)

def mmnorm(v):
    """Live dump mixes mm (<10) and mil (>=10) for pad dims; normalize to mil."""
    return v*1000/25.4 if abs(v) < 10 else v

def body_box(c, fp):
    L, W = fp_LW(fp)
    if not L:
        return None
    rot = abs(c['rotation']) % 180
    w, h = (W, L) if rot == 90 else (L, W)
    return (c['x']-w/2, c['y']-h/2, c['x']+w/2, c['y']+h/2)

def inter(a, b):
    if not a or not b: return 0.0
    x = min(a[2], b[2]) - max(a[0], b[0])
    y = min(a[3], b[3]) - max(a[1], b[1])
    return x*y if x > 0 and y > 0 else 0.0

def pads(c):
    out = []
    for p in c.get('pads', []):
        sh = p.get('shape') or []
        if len(sh) >= 3:
            w, h = mmnorm(sh[1]), mmnorm(sh[2])
        else:
            w, h = mmnorm(p.get('width') or 0), mmnorm(p.get('height') or 0)
        out.append((p['padNumber'], p['x'], p['y'], max(w, h)/2, p.get('net') or ''))
    return out

def main():
    live = json.load(open(sys.argv[1], encoding='utf-8'))
    old = json.load(open(sys.argv[2], encoding='utf-8'))
    fps = {c['des']: c.get('fp') for c in old['comps']}
    cs = live['components']
    out = {'n': len(cs), 'conflicts': [], 'outline': live.get('outline')}

    # outline bbox from live (mil)
    ob = live['outline']['bbox']
    OX0, OY0, OX1, OY1 = ob['minX'], ob['minY'], ob['maxX'], ob['maxY']

    boxes = {}
    for c in cs:
        d = c['designator']
        boxes[d] = body_box(c, fps.get(d))
    # body overlaps
    for a, b in combinations(cs, 2):
        if a['layer'] != b['layer']:
            continue
        A, B = boxes[a['designator']], boxes[b['designator']]
        ov = inter(A, B)
        if ov > 4:
            out['conflicts'].append({'kind': 'body', 'a': a['designator'], 'b': b['designator'],
                                     'ov_mil2': round(ov, 1), 'a_box': A, 'b_box': B})
    # pad overlaps (same layer TH pads are on all copper layers -> compare regardless of comp side
    # but SMD pads only on their side; TH pads layer 12? live pad layer 12 means multi)
    padmap = {c['designator']: pads(c) for c in cs}
    for a, b in combinations(cs, 2):
        da, db = a['designator'], b['designator']
        worst = 0.0; pair = None
        for n1, x1, y1, r1, net1 in padmap[da]:
            for n2, x2, y2, r2, net2 in padmap[db]:
                dist = ((x1-x2)**2 + (y1-y2)**2) ** 0.5
                ov = r1 + r2 - 2.0 - dist
                if ov > worst:
                    worst = ov; pair = (n1, n2, net1, net2)
        if worst > 0:
            out['conflicts'].append({'kind': 'pad', 'a': da, 'b': db, 'ov_mil': round(worst, 2),
                                     'pair': pair, 'a_layer': a['layer'], 'b_layer': b['layer']})
    # outline containment (pads)
    out['outside'] = []
    for c in cs:
        d = c['designator']
        for n, x, y, r, net in padmap[d]:
            if x-r < OX0+10 or x+r > OX1-10 or y-r < OY0+10 or y+r > OY1-10:
                out['outside'].append({'des': d, 'pin': n, 'x': x, 'y': y, 'r': r})
                break
    print('components', len(cs))
    print('body/pad conflicts:', len(out['conflicts']))
    for x in out['conflicts']:
        print(' ', x)
    print('pads outside outline(10mil):', len(out['outside']))
    for x in out['outside'][:10]:
        print(' ', x)
    if len(sys.argv) > 3:
        json.dump(out, open(sys.argv[3], 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return 0 if not out['conflicts'] and not out['outside'] else 1

if __name__ == '__main__':
    sys.exit(main())
