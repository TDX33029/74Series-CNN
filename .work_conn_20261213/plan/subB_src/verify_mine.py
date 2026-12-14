# -*- coding: utf-8 -*-
"""Independent verifier: connectivity / endpoint-on-pad / geometry sanity.
Usage: python verify_plan.py <plan.json>
Reads pads_new_layout.json relative to repo root (run from repo root).
"""
import json, math, sys, collections

pf = sys.argv[1]
plan = json.load(open(pf, encoding='utf-8'))
import os as _os
live = json.load(open(_os.environ.get('PADS_FILE', r".work_conn_20261213/plan/pads_new_layout.json"), encoding='utf-8'))
nets = json.load(open(r".work_conn_20261213/plan/signal_nets_new.json", encoding='utf-8'))

PADS = []
for ds, info in live.items():
    for p in info['pads']:
        w = p.get('width') or 63.0
        h = p.get('height') or 63.0
        if min(w, h) < 5:
            w = h = max(w, h)
        PADS.append((ds, p.get('net') or '', p['x'], p['y'], max(w, h) / 2.0))

# per-net pad coordinates come from the layout under test (positions + net names)
NETPTS = collections.defaultdict(list)
for _ds, _info in live.items():
    for _p in _info['pads']:
        if _p.get('net'):
            NETPTS[_p['net']].append({'x': _p['x'], 'y': _p['y'], 'conn': _ds, 'pin': _p.get('padNumber')})

PADH = 31.5
VR = 10.0
PADCLR = 9.0          # pad_r + 3 + 6 (for 63 mil pads)
bylayer = collections.defaultdict(list)   # layer -> list of (net, x1,y1,x2,y2, width)


def seg_pt(x1, y1, x2, y2, px, py):
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy
    if L2 == 0:
        return math.hypot(px - x1, py - y1)
    t = max(0, min(1, ((px - x1) * dx + (py - y1) * dy) / L2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def seg_seg(a, b, c, d):
    return min(seg_pt(c[0], c[1], d[0], d[1], a[0], a[1]),
               seg_pt(c[0], c[1], d[0], d[1], b[0], b[1]),
               seg_pt(a[0], a[1], b[0], b[1], c[0], c[1]),
               seg_pt(a[0], a[1], b[0], b[1], d[0], d[1]))


# --- exact full clearance check (independent of check21's midpoint bucket) ---
bucket = {}
for r in PADS:
    bucket.setdefault((int(r[2] // 400), int(r[3] // 400)), []).append(r)


def near(x, y, rad):
    out = []
    for bx in range(int((x - rad) // 400), int((x + rad) // 400) + 1):
        for by in range(int((y - rad) // 400), int((y + rad) // 400) + 1):
            out += bucket.get((bx, by), [])
    return out


errs = collections.Counter()
badnets = collections.defaultdict(set)
vias_all = []
for e in plan:
    net = e['net']
    if e['failed']:
        continue
    for ln in e['lines']:
        if e['width'] != 6:
            errs['width'] += 1
            badnets[net].add('width')
        bylayer[ln['Layer']].append((net, ln['X1'], ln['Y1'], ln['X2'], ln['Y2']))
    for vx, vy in e['vias']:
        vias_all.append((net, vx, vy))

# track vs pad (full-length sampling: every 5 mil along the segment)
for lay, lst in bylayer.items():
    for (net, x1, y1, x2, y2) in lst:
        L = math.hypot(x2 - x1, y2 - y1)
        n = max(1, int(L // 5) + 1)
        pts = [(x1 + (x2 - x1) * i / n, y1 + (y2 - y1) * i / n) for i in range(n + 1)]
        cand = {}
        for (px, py) in pts:
            for r in near(px, py, 60):
                cand[(r[0], r[2], r[3])] = r
        for r in cand.values():
            if r[1] == net:
                continue
            d = seg_pt(x1, y1, x2, y2, r[2], r[3]) - r[4] - 3.0
            if d < 6.0:
                errs['track-pad'] += 1
                badnets[net].add('track-pad')

# via vs pad
for (net, vx, vy) in vias_all:
    for r in near(vx, vy, 60):
        cd = math.hypot(vx - r[2], vy - r[3])
        if r[1] == net:
            if cd < 49.31:
                errs['via-ownpad'] += 1
                badnets[net].add('via-ownpad')
        else:
            if cd - VR - r[4] < 6.0:
                errs['via-pad'] += 1
                badnets[net].add('via-pad')

# via vs via
for i in range(len(vias_all)):
    n1, x1, y1 = vias_all[i]
    for j in range(i + 1, len(vias_all)):
        n2, x2, y2 = vias_all[j]
        if n1 == n2:
            continue
        cd = math.hypot(x1 - x2, y1 - y2)
        if cd < 60:
            if cd - 2 * VR < 6.0:
                errs['via-via'] += 1
                badnets[n1].add('via-via')
                badnets[n2].add('via-via')
            if cd - 2 * 6.0 < 11.81:
                errs['hole-hole'] += 1
                badnets[n1].add('hole-hole')

# track vs via
for lay, lst in bylayer.items():
    for (net, x1, y1, x2, y2) in lst:
        for (n2, vx, vy) in vias_all:
            if n2 == net:
                continue
            if (vx < min(x1, x2) - 40 or vx > max(x1, x2) + 40 or
                    vy < min(y1, y2) - 40 or vy > max(y1, y2) + 40):
                continue
            cd = seg_pt(x1, y1, x2, y2, vx, vy)
            if cd - VR - 3.0 < 6.0:
                errs['track-via'] += 1
                badnets[net].add('track-via')

# track vs track (same layer, different nets) -- exact sweep-line, no sampling
for lay, lst in bylayer.items():
    items = []
    for (net, x1, y1, x2, y2) in lst:
        items.append((net, x1, y1, x2, y2, min(x1, x2), max(x1, x2), min(y1, y2), max(y1, y2)))
    order = sorted(range(len(items)), key=lambda k: items[k][5])
    active = []
    for idx in order:
        it = items[idx]
        minx = it[5]
        active = [a for a in active if items[a][6] > minx - 12.5]
        for a in active:
            ita = items[a]
            if ita[0] == it[0]:
                continue
            if ita[7] > it[8] + 12.5 or ita[8] < it[7] - 12.5:
                continue
            d = seg_seg((it[1], it[2]), (it[3], it[4]), (ita[1], ita[2]), (ita[3], ita[4])) - 6.0
            if d < 6.0:
                errs['track-track'] += 1
                badnets[it[0]].add('track-track')
                badnets[ita[0]].add('track-track')
        active.append(idx)

# copper vs board edge
BX0, BX1, BY0, BY1 = 0, 12598.4252, -3937.0079, 0
for e in plan:
    if e['failed']:
        continue
    for ln in e['lines']:
        m = min(ln['X1'], ln['X2']) - BX0
        m = min(m, BX1 - max(ln['X1'], ln['X2']))
        m = min(m, min(ln['Y1'], ln['Y2']) - BY0)
        m = min(m, BY1 - max(ln['Y1'], ln['Y2']))
        if m - 3.0 < 12.0:
            errs['edge'] += 1
            badnets[e['net']].add('edge')
    for vx, vy in e['vias']:
        m = min(vx - BX0, BX1 - vx, vy - BY0, BY1 - vy)
        if m - 10.0 < 12.0:
            errs['edge-via'] += 1
            badnets[e['net']].add('edge-via')

# connectivity: every pad must be an endpoint (segment vertex) or under a via on that net
# Also build net graph connectivity per net: all copper must form one connected component
ver = collections.defaultdict(list)   # net -> list of ("P",x,y) vertices / ("V",x,y)
seglist = collections.defaultdict(list)
plan_by_net = {}
for e in plan:
    net = e['net']
    plan_by_net[net] = e
    if e['failed']:
        continue
    for ln in e['lines']:
        seglist[net].append((ln['Layer'], ln['X1'], ln['Y1'], ln['X2'], ln['Y2']))
    for vx, vy in e['vias']:
        ver[net].append(('V', vx, vy))

not_reached = collections.Counter()
netfail = set()
routed = [e for e in plan if not e['failed'] and e['lines']]
for e in routed:
    net = e['net']
    if net == 'GND' or net == '+5V' or net == '+VLED':
        continue
    pts = NETPTS.get(net) or nets.get(net)
    if not pts:
        errs['net-not-in-input'] += 1
        continue
    # vertices: all segment endpoints + vias
    vs = []
    for (L, x1, y1, x2, y2) in seglist[net]:
        vs.append((x1, y1)); vs.append((x2, y2))
    for (_, vx, vy) in ver[net]:
        vs.append((vx, vy))
    for p in pts:
        px, py = p['x'], p['y']
        ok = any(math.hypot(px - vx, py - vy) <= PADH for (vx, vy) in vs)
        # a via sitting on the pad also counts
        if not ok:
            ok = any(math.hypot(px - vx, py - vy) <= PADH for (_, vx, vy) in ver[net])
        if not ok:
            not_reached[net] += 1
            netfail.add(net)

    # connectivity of the copper itself: union segments on the same layer that touch
    segs = seglist[net]
    n = len(segs)
    parent = list(range(n))
    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    def union(a, b):
        ra, rb = find(a), find(b)
        if ra != rb:
            parent[ra] = rb
    for a in range(n):
        for b in range(a + 1, n):
            sa, sb = segs[a], segs[b]
            if sa[0] != sb[0]:
                continue
            if seg_seg((sa[1], sa[2]), (sa[3], sa[4]), (sb[1], sb[2]), (sb[3], sb[4])) <= 2.0:
                union(a, b)
    # a through-hole pad joins every layer: union segments that touch a pad of this net
    for p in pts:
        hit = [k for k in range(n)
               if seg_pt(segs[k][1], segs[k][2], segs[k][3], segs[k][4], p['x'], p['y']) <= PADH]
        for k in hit[1:]:
            union(hit[0], k)
    for (_, vx, vy) in ver[net]:
        hit = [k for k in range(n) if seg_pt(segs[k][1], segs[k][2], segs[k][3], segs[k][4], vx, vy) <= 2.0]
        for k in hit[1:]:
            union(hit[0], k)
    comps = len({find(k) for k in range(n)}) if n else 0

    if comps > 1:
        errs['multi-component'] += 1
        badnets[net].add('multi-component')

print('checked plan:', pf)
print('routed nets:', len(routed))
print('violations:', dict(errs), 'total:', sum(errs.values()))
print('nets with unreached pads:', len(not_reached))
if not_reached:
    for n, c in list(not_reached.items())[:15]:
        print('   UNREACHED', n, c)
print('bad nets:', len(badnets))
for n in list(badnets)[:10]:
    print('   BAD', n, sorted(badnets[n]))
