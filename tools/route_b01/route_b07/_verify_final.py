"""Offline comparison of final vs baseline dump for B07-2_POOL2."""
import collections
import json
import os
import sys

OUT = os.path.dirname(os.path.abspath(__file__))
before = json.load(open(os.path.join(OUT, 'B07-2_POOL2_before.json'), encoding='utf-8'))
after = json.load(open(os.path.join(OUT, 'B07-2_POOL2_final.json'), encoding='utf-8'))
drc = json.load(open(os.path.join(OUT, 'B07-2_POOL2_final_drc.json'), encoding='utf-8'))


def norm(x):
    return json.dumps(x, sort_keys=True, ensure_ascii=False)


print('=== identity ===')
print('doc', after['capture']['documentUuid'], 'window', after['capture']['windowId'])
print('=== layers ===')
print('before', before['copperLayers'], 'after', after['copperLayers'])
print('=== zero-change checks ===')
for key in ('components', 'silk', 'outline'):
    print(key, 'identical:', norm(before.get(key)) == norm(after.get(key)))
print('=== copper ===')
c = after['copper']
for k in ('lines', 'arcs', 'vias', 'pours', 'poured', 'regions', 'fills'):
    v = c.get(k)
    print(k, len(v) if isinstance(v, list) else v)
print('routedLines:', after.get('routedLines'))

nets_with_copper = set()
for l in c.get('lines', []):
    if l.get('net'):
        nets_with_copper.add(l['net'])
for v in c.get('vias', []):
    if v.get('net'):
        nets_with_copper.add(v['net'])
netpads = collections.defaultdict(set)
for comp in after['components']:
    for pad in comp.get('pads', []):
        if pad.get('net'):
            netpads[pad['net']].add((comp['designator'], pad.get('padNumber')))
ignore = {'GND', '+5V', '+VLED'}
signal = {n for n, v in netpads.items() if n not in ignore and len(v) >= 2}
routed = {n for n in signal if n in nets_with_copper}
unrouted = sorted(signal - routed)
print('=== routing result ===')
print('signal nets total:', len(signal), 'routed:', len(routed), 'unrouted:', len(unrouted))
print('unrouted nets:', unrouted)
print('=== DRC ===')
print('passed:', drc.get('passed'), 'total:', drc.get('total'), 'counts:', json.dumps(drc.get('counts'), ensure_ascii=False))
print('clearance-like:', {k: v for k, v in (drc.get('counts') or {}).items()
                          if 'clearance' in k.lower() or 'short' in k.lower() or '间距' in k or '短路' in k})
