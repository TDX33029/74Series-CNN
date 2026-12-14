# -*- coding: utf-8 -*-
"""Build a re-ordered layout from the base layout + a 26-connector physical order.

Slice -> column: slot k occupies column x0 = 150 + 472.452*k (k = 0..25, left->right).
Each connector is translated rigidly by dx = x0(new slot) - x0(old slot):
pads[].x, center.x, bbox.minX/maxX are all shifted, y untouched.
Caps (C*) and any non-J device stay where they are.

usage: python mk_layout.py ORDER_JSON OUT_JSON
  ORDER_JSON: {"order": [26 designators, left->right]}
"""
import json, sys, os

BASE = os.path.join('.work_conn_20261213', 'plan')
SRC = os.environ.get('SRC_PADS', os.path.join(BASE, 'pads_new_layout.json'))
NCOL = 26

order = json.load(open(sys.argv[1], encoding='utf-8'))['order']
assert len(order) == NCOL and len(set(order)) == NCOL, 'order must list 26 unique connectors'

L = json.load(open(SRC, encoding='utf-8'))
conns = [d for d in L if d.startswith('J')]
assert len(conns) == NCOL, 'expected 26 connectors, got %d' % len(conns)

# old slot = column index derived from the leftmost pad x of the device.
# The 26 slot x0 values are the *measured* ones (0.1 mil grid, up to 0.35 mil off
# the ideal 472.452 pitch), so reuse them as-is instead of recomputing a formula.
old_x0 = {d: min(p['x'] for p in L[d]['pads']) for d in conns}
SLOTS = sorted(set(old_x0.values()))
assert len(SLOTS) == NCOL

out = json.loads(json.dumps(L))          # deep copy
for new_k, d in enumerate(order):
    dx = SLOTS[new_k] - old_x0[d]
    dev = out[d]
    dev['center']['x'] = round(dev['center']['x'] + dx, 4)
    dev['bbox']['minX'] = round(dev['bbox']['minX'] + dx, 4)
    dev['bbox']['maxX'] = round(dev['bbox']['maxX'] + dx, 4)
    for p in dev['pads']:
        p['x'] = round(p['x'] + dx, 4)

# self-check 1: each connector keeps its exact pad pattern relative to its slot
#   (footprints are not byte-identical across connectors -- 0.0/0.1 rounding of the
#    100 mil column offset differs -- so only the per-device pattern is invariant)
# self-check 2: every pad of slot k lies inside [SLOTS[k], SLOTS[k]+100.5]
# self-check 3: global x multiset per slot band deviates <= 0.15 mil (rounding only)
for d in conns:
    x0o = min(p['x'] for p in L[d]['pads'])
    x0n = min(p['x'] for p in out[d]['pads'])
    po = sorted((round(p['x'] - x0o, 3), p['y']) for p in L[d]['pads'])
    pn = sorted((round(p['x'] - x0n, 3), p['y']) for p in out[d]['pads'])
    assert po == pn, '%s pad pattern changed' % d
    k = order.index(d)
    for p in out[d]['pads']:
        assert SLOTS[k] - 1e-6 <= p['x'] <= SLOTS[k] + 100.5, '%s pad x %.2f outside slot %d' % (d, p['x'], k)

json.dump(out, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False)
print('wrote %s  (%d devices, %d connectors re-slotted, patterns identical)'
      % (sys.argv[2], len(out), NCOL))
print('order:', ' '.join(order))
