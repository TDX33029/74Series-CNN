#!/usr/bin/env python3
"""Analyze LED<->Q<->R pairing from board.json net connectivity."""
import json, re, sys, collections

board = json.load(open(sys.argv[1], encoding='utf-8'))
comps = {c['des']: c for c in board['comps']}

# net -> list of (des, pin)
net2pins = collections.defaultdict(list)
for des, c in comps.items():
    for p in c.get('pins', []):
        net = p.get('net')
        if net:
            net2pins[net].append((des, p['n']))

def others(net, des):
    return [(d, p) for d, p in net2pins.get(net, []) if d != des]

leds = sorted([d for d in comps if d.startswith('LED')],
              key=lambda x: comps[x]['des'])
sig_leds = [d for d in leds if not re.match(r'^LEDP\d', d)]
pwr_leds = [d for d in leds if re.match(r'^LEDP\d', d)]
print('signal LEDs', len(sig_leds), 'power LEDs', len(pwr_leds), pwr_leds)

used_q, used_r = set(), set()
groups = {}
for led in sig_leds:
    pins = {p['n']: p.get('net') for p in comps[led]['pins']}
    n1, n2 = pins.get('1'), pins.get('2')
    q = [d for d, p in others(n1, led) if d.startswith('Q')]
    r_v = [d for d, p in others(n2, led) if d.startswith('R') and not d.startswith('RP')]
    r_b = []
    if q:
        qp = {p['n']: p.get('net') for p in comps[q[0]]['pins']}
        for pn, net in qp.items():
            if net and net != 'GND' and net != n1:
                r_b += [d for d, p in others(net, q[0]) if d.startswith('R') and not d.startswith('RP')]
    groups[led] = {'net1': n1, 'net2': n2, 'Q': q, 'R_vled': r_v, 'R_base': r_b}
    used_q.update(q); used_r.update(r_v); used_r.update(r_b)
    print(f'{led:24s} n1={n1:8s} Q={q}  n2={n2:8s} Rv={r_v}  Rbase={r_b}')

allq = set(d for d in comps if d.startswith('Q'))
allr = set(d for d in comps if d.startswith('R') and not d.startswith('RP'))
print('\n=== extra Q (not used in standard groups) ===', sorted(allq - used_q))
print('=== extra R (not used in standard groups) ===', sorted(allr - used_r))
print('counts: Q used', len(used_q), '/', len(allq), ' R used', len(used_r), '/', len(allr))

# For extra Q/R, show their nets
print('\n=== extra Q/R net details ===')
for d in sorted((allq - used_q) | (allr - used_r)):
    print(d, [(p['n'], p.get('net')) for p in comps[d]['pins']])

# RP details
print('\n=== RP / LEDP details ===')
for d in comps:
    if d.startswith('RP') or re.match(r'^LEDP\d', d):
        print(d, [(p['n'], p.get('net')) for p in comps[d]['pins']])
