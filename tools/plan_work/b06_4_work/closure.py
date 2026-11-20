# -*- coding: utf-8 -*-
"""Electrical closure analysis: LED <-> Q/R modules via pad nets."""
import json, collections

BD = r"D:\Document\tempPrj\74Series-CNN\tools\plan_work\data\B06-4_CONV2_board.json"
d = json.load(open(BD, encoding='utf-8'))
comps = d['comps']

# net -> [(des, pin_n, padshape)] for all pads
netmap = collections.defaultdict(list)
for c in comps:
    for p in c['pins']:
        if p.get('__err'):
            continue
        netmap[p.get('net', '')].append((c['des'], p.get('n'), p['pad'][0]))

leds = sorted(c['des'] for c in comps if c['des'].startswith('LED'))
qs = sorted(c['des'] for c in comps if c['des'].startswith('Q'))
rs = sorted(c['des'] for c in comps if c['des'].startswith('R'))

print('=== LEDs:', len(leds))
for led in leds:
    c = next(x for x in comps if x['des'] == led)
    padnets = [p.get('net', '') for p in c['pins']]
    print('\nLED %s rot=%s layer=%s pads=%s' % (led, c['rot'], c['layer'], padnets))
    for pn in set(padnets):
        peers = [x for x in netmap[pn] if x[0] != led]
        q_peers = [x[0] for x in peers if x[0].startswith('Q')]
        r_peers = [x[0] for x in peers if x[0].startswith('R')]
        other = [x[0] for x in peers if not x[0].startswith(('Q', 'R', 'LED', 'J'))]
        j_peers = [x[0] for x in peers if x[0].startswith('J')]
        print('   net %-30s Q=%s R=%s otherU=%s J=%s' % (pn, q_peers, r_peers, other, len(j_peers)))

print('\n\n=== Qs:', len(qs))
for q in qs:
    c = next(x for x in comps if x['des'] == q)
    padnets = [p.get('net', '') for p in c['pins']]
    led_peers, r_peers = set(), set()
    for pn in set(padnets):
        for des, _, _ in netmap[pn]:
            if des.startswith('LED'):
                led_peers.add(des)
            if des.startswith('R'):
                r_peers.add(des)
    print('Q %-7s nets=%-40s LEDs=%s R=%s' % (q, padnets, sorted(led_peers), sorted(r_peers)))

print('\n\n=== Rs:', len(rs))
for r in rs:
    c = next(x for x in comps if x['des'] == r)
    padnets = [p.get('net', '') for p in c['pins']]
    led_peers, q_peers = set(), set()
    for pn in set(padnets):
        for des, _, _ in netmap[pn]:
            if des.startswith('LED'):
                led_peers.add(des)
            if des.startswith('Q'):
                q_peers.add(des)
    print('R %-7s nets=%-42s LEDs=%s Q=%s' % (r, padnets, sorted(led_peers), sorted(q_peers)))
