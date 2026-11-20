# -*- coding: utf-8 -*-
"""Chip-pair connectivity weights + header adjacency for signal-flow column ordering."""
import json, collections

BD = r"D:\Document\tempPrj\74Series-CNN\tools\plan_work\data\B06-4_CONV2_board.json"
d = json.load(open(BD, encoding='utf-8'))
comps = d['comps']

POW = {'GND', 'VCC', '+5V', '+VLED', 'VCCIO'}

# net -> comps on it (excluding J and LED/Q/R passive indicators)
netc = collections.defaultdict(set)
netname_nets = collections.defaultdict(set)  # real net name -> internal $ nets bridged? no; just collect
for c in comps:
    for p in c['pins']:
        netc[p.get('net', '')].add(c['des'])

chips = [c['des'] for c in comps if c['des'].startswith('U')]
jdes = [c['des'] for c in comps if c['des'].startswith('J')]

pairw = collections.Counter()
hdrw = collections.Counter()
chip_nets = collections.defaultdict(list)
for net, ds in netc.items():
    us = sorted(x for x in ds if x.startswith('U'))
    js = [x for x in ds if x.startswith('J')]
    for u in us:
        chip_nets[u].append(net)
    if not us:
        continue
    p = net in POW or net.startswith('$')
    for i in range(len(us)):
        for k in range(i + 1, len(us)):
            pairw[(us[i], us[k])] += 1
    if js:
        for u in us:
            hdrw[u] += 1

print('=== header-connected chips (net count shared with J20504):')
for u, w in hdrw.most_common():
    print('  %-7s %d' % (u, w))
print('  (no header):', [u for u in chips if u not in hdrw])

print('\n=== chip-pair weights (>=2), power/internal nets included count:')
for (a, b), w in sorted(pairw.items(), key=lambda kv: -kv[1]):
    if w >= 2:
        print('  %-7s %-7s %d' % (a, b, w))

# show each chip's non-internal named nets to infer function
print('\n=== per-chip named nets (non-$, non-power):')
for u in sorted(chips):
    named = sorted(set(n for n in chip_nets[u] if not n.startswith('$') and n not in POW))
    internal = len(set(n for n in chip_nets[u] if n.startswith('$')))
    print('  %-7s named=%s' % (u, named))
