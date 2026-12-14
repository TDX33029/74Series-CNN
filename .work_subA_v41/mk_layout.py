#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Build subA_pads_layout.json: permute the 26 connector blocks (connector + its caps)
into the same 26 x-slots.  Pure translation per block => local geometry preserved.
Also emits a placement map for auditing.
"""
import json, sys, math

SRC = '.work_conn_20261213/plan/pads_new_layout.json'
ORDER = json.load(open('.work_subA_v41/order_best.json', encoding='utf-8'))['order'] if len(sys.argv) < 2 else json.load(open(sys.argv[1], encoding='utf-8'))['order']
OUT = '.work_conn_20261213/plan/subA_pads_layout.json'
P = json.load(open(SRC, encoding='utf-8'))

conns = sorted([d for d in P if d.startswith('J')], key=lambda d: min(q['x'] for q in P[d]['pads']))
caps = [d for d in P if d.startswith('C')]
XC = {d: min(q['x'] for q in P[d]['pads']) for d in conns}
slots = sorted(XC.values())
print('slots:', [round(s, 1) for s in slots])

# --- assign each cap to a connector by its known x-offset geometry
assign = {d: [] for d in conns}
for c in caps:
    pads = P[c]['pads']
    xs = sorted({round(p['x'], 3) for p in pads})
    ys = sorted({round(p['y'], 3) for p in pads})
    cands = []
    if len(xs) == 1:                       # vertical cap -> xc + 288.8
        cands.append(xs[0] - 288.8)
    else:                                  # horizontal cap -> min x = xc + 239.6
        cands.append(xs[0] - 239.6)
        cands.append(xs[-1] - 338.0)
    d0, best = 1e9, None
    for cand in cands:
        for k, xc in XC.items():
            if abs(cand - xc) < d0:
                d0, best = abs(cand - xc), k
    assert d0 < 15.0, (c, xs, d0, best)
    assign[best].append(c)
print('caps per connector:', {k: len(v) for k, v in assign.items()})
assert sum(len(v) for v in assign.values()) == len(caps)

# block pad extent per connector
def block_keys(c):
    return [c] + assign[c]

extent = {}
for c in conns:
    xs = []
    for k in block_keys(c):
        xs += [p['x'] for p in P[k]['pads']]
    extent[c] = (min(xs) - XC[c], max(xs) - XC[c])
print('block local extent (min,max) offsets:', set((round(a, 1), round(b, 1)) for a, b in extent.values()))

# --- new positions
pos_new = {}
for i, c in enumerate(ORDER):
    pos_new[c] = slots[i]
delta = {c: pos_new[c] - XC[c] for c in conns}
print('max |delta| %.1f mil' % max(abs(v) for v in delta.values()))

new = {}
for k, info in P.items():
    dx = 0.0
    if k in XC:
        dx = delta[k]
    elif any(k in assign[c] for c in conns):
        for c in conns:
            if k in assign[c]:
                dx = delta[c]
                break
    padlist = []
    for p in info['pads']:
        q = dict(p)
        q['x'] = p['x'] + dx
        padlist.append(q)
    ni = dict(info)
    ni['pads'] = padlist
    if 'center' in info and info['center']:
        ni['center'] = dict(info['center'])
        ni['center']['x'] = info['center']['x'] + dx
    if 'bbox' in info and info['bbox']:
        b = dict(info['bbox'])
        b['minX'] = info['bbox']['minX'] + dx
        b['maxX'] = info['bbox']['maxX'] + dx
        ni['bbox'] = b
    new[k] = ni

# --- audit: overlap between blocks, board edges
allp = []
for k, info in new.items():
    for p in info['pads']:
        allp.append((k, p.get('net') or '', p['x'], p['y'], max(p.get('width') or 63, p.get('height') or 63) / 2.0))
bad = []
for i in range(len(allp)):
    for j in range(i + 1, len(allp)):
        a, b = allp[i], allp[j]
        if a[0] == b[0]:
            continue
        d = math.hypot(a[2] - b[2], a[3] - b[3])
        if d < a[4] + b[4] - 1e-6:
            bad.append((a[0], b[0], round(d, 2), a[4] + b[4]))
print('cross-block pad overlaps:', len(bad), bad[:5])
xs = [p[2] for p in allp]
ys = [p[3] for p in allp]
print('pad x %.1f..%.1f  y %.1f..%.1f  board 0..12598.4 / -3937..0' % (min(xs), max(xs), min(ys), max(ys)))
json.dump(new, open(OUT, 'w'), ensure_ascii=False)
json.dump({'order': ORDER, 'slots': slots, 'xc_old': XC, 'delta': delta,
           'caps': assign}, open('.work_subA_v41/layout_map.json', 'w'), ensure_ascii=False, indent=1)
print('wrote', OUT)
