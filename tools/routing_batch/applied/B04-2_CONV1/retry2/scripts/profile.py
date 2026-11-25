#!/usr/bin/env python3
"""Y-profile analysis: at each y, which chips' pads are present, sum of their X widths.
Necessary condition for a 6-mil-gap legal packing: sum(widths)+6*(n+1) <= available span."""
import json, sys
sys.path.insert(0, 'tools/routing_batch/applied/B04-2_CONV1/retry2/scripts')
from pmodel import mil

dump = json.load(open(sys.argv[1], encoding='utf-8'))
BX0, BX1 = 0.0, 3937.01
GAP = 5.984
comps = [c for c in dump['components'] if c['designator'].startswith('U')]
J = [c for c in dump['components'] if c['designator'].startswith('J')]
LED = [c for c in dump['components'] if c['designator'].startswith('LED')]
def xr(c):
    return (min(p['x']-mil(p['width'])/2 for p in c['pads']),
            max(p['x']+mil(p['width'])/2 for p in c['pads']))
def yr(c):
    return (min(p['y']-mil(p['height'])/2 for p in c['pads']),
            max(p['y']+mil(p['height'])/2 for p in c['pads']))
avail = min(xr(c)[0] for c in LED) - max(xr(c)[1] for c in J)
print('available span between J and LED = %.2f mil ; GAP=%.3f' % (avail, GAP))

info = [(c['designator'], xr(c)[0], xr(c)[1], yr(c)[0], yr(c)[1]) for c in comps]
# sample every 5 mil
lo = min(i[3] for i in info); hi = max(i[4] for i in info)
worst = []
y = lo
while y <= hi:
    present = [i for i in info if i[3] <= y <= i[4]]
    w = sum(i[2]-i[1] for i in present)
    need = w + GAP*(len(present)+1)
    worst.append((need-avail, y, len(present), w, [p[0] for p in present]))
    y += 5.0
worst.sort(reverse=True)
print('\n== worst over-subscription points (need - available) ==')
seen = set()
shown = 0
for over, yy, n, w, names in worst:
    if over <= 0: break
    key = tuple(sorted(names))
    if key in seen: continue
    seen.add(key); shown += 1
    print('  y=%9.1f  n=%d sumW=%.1f over=%+8.1f  %s' % (yy, n, w, over, ','.join(sorted(names))))
    if shown >= 12: break
print('\nworst over = %.1f mil ; number of 5-mil samples over budget = %d / %d' % (
    worst[0][0], sum(1 for o in worst if o[0] > 0), len(worst)))
