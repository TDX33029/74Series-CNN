# -*- coding: utf-8 -*-
"""Export pads/nets to a compact text format for the C router.
Coordinates in 0.1 mil (tenths) integers.
"""
import json, sys, os

BASE = os.path.join('.work_conn_20261213', 'plan')
PADS_IN = os.environ.get('PADS_FILE', os.path.join(BASE, 'pads_new_layout.json'))
L = json.load(open(PADS_IN, encoding='utf-8'))
N = json.load(open(os.path.join(BASE, 'signal_nets_new.json'), encoding='utf-8'))

multi = {k: v for k, v in N.items() if len(v) >= 2}
POWER = {'GND', '+5V', '+VLED'}
routable = sorted(k for k in multi if k not in POWER)
netid = {name: i + 1 for i, name in enumerate(routable)}
NO_NET = 0
BLOCK_ALL = -1

pads = []          # (x10, y10, netid, r10)
for ds, info in L.items():
    for p in info['pads']:
        w = p.get('width') or 63.0
        h = p.get('height') or 63.0
        if min(w, h) < 5:
            w = h = max(w, h)
        r = max(w, h) / 2.0
        nm = p.get('net') or ''
        nid = netid.get(nm, NO_NET)
        pads.append((int(round(p['x'] * 10)), int(round(p['y'] * 10)), nid, int(round(r * 10))))

# net -> list of pad indices (only routable nets)
netpads = {i: [] for i in netid.values()}
for pi, (x, y, nid, r) in enumerate(pads):
    if nid:
        netpads[nid].append(pi)

out = sys.argv[1] if len(sys.argv) > 1 else os.path.join(BASE, 'subB_src', 'route_in.txt')
with open(out, 'w', encoding='utf-8') as f:
    f.write('%d %d\n' % (len(pads), len(routable)))
    for x, y, nid, r in pads:
        f.write('%d %d %d %d\n' % (x, y, nid, r))
    for name in routable:
        pl = netpads[netid[name]]
        f.write('%d %s %d\n' % (netid[name], name, len(pl)))
        f.write(' '.join(str(i) for i in pl) + '\n')
print('pads', len(pads), 'nets', len(routable))
# sanity: every routable net has >=2 pads belonging to it
bad = [n for n in routable if len(netpads[netid[n]]) < 2]
print('nets with <2 pads:', len(bad), bad[:5])
