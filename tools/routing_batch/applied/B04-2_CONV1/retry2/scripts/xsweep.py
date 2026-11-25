#!/usr/bin/env python3
"""X-space audit: how much slack exists left/right, and what clearance each column pair has."""
import json, sys, collections
sys.path.insert(0, 'tools/routing_batch/applied/B04-2_CONV1/retry2/scripts')
from pmodel import gap_mil, mil

dump = json.load(open(sys.argv[1], encoding='utf-8'))
comps = dump['components']
BOARD = (0.0, 3937.01, -3228.35, 0.0)

def pad_extent_x(p):
    w = mil(p['width'])
    return p['x']-w/2, p['x']+w/2

gminx = 1e9; gmaxx = -1e9
for c in comps:
    for p in c.get('pads') or []:
        a, b = pad_extent_x(p)
        gminx = min(gminx, a); gmaxx = max(gmaxx, b)
print('pads global X span: %.2f .. %.2f  (board %s .. %s)' % (gminx, gmaxx, BOARD[0], BOARD[1]))
print('left slack = %.2f mil ; right slack = %.2f mil ; total = %.2f mil' % (
    gminx-BOARD[0], BOARD[1]-gmaxx, (gminx-BOARD[0])+(BOARD[1]-gmaxx)))

# group chips into columns
cols = collections.defaultdict(list)
for c in comps:
    if not c['designator'].startswith('U'): continue
    cols[round(c['x']/5.0)*5].append(c)
keys = sorted(cols)
print('\ncolumns:', ['%.0f(%d)' % (k, len(cols[k])) for k in keys])

def col_pad_x_range(k):
    lo = min(pad_extent_x(p)[0] for c in cols[k] for p in c['pads'])
    hi = max(pad_extent_x(p)[1] for c in cols[k] for p in c['pads'])
    return lo, hi

print('\nadjacent column pad X gaps (need 5.984 mil minimum, target 20):')
prev = None
for k in keys:
    lo, hi = col_pad_x_range(k)
    if prev:
        plo, phi = col_pad_x_range(prev)
        print('  %.0f -> %.0f : gap = %8.3f mil' % (prev, k, lo-phi))
    prev = k

# fixed neighbours: J on left, LED/Q/R on right
J = [c for c in comps if c['designator'].startswith('J')]
led = [c for c in comps if c['designator'].startswith(('LED','Q','R','RP'))]
jx = max(pad_extent_x(p)[1] for c in J for p in c['pads'])
lo1, _ = col_pad_x_range(keys[0])
print('  J20302 -> %.0f : gap = %.3f mil' % (keys[0], lo1-jx))
ledx = min(pad_extent_x(p)[0] for c in led if c['designator'].startswith('LED') for p in c['pads'])
_, hi8 = col_pad_x_range(keys[-1])
print('  %.0f -> LED : gap = %.3f mil' % (keys[-1], ledx-hi8))

# vertical slack within each column
print('\nwithin-column vertical gaps (pad row sets):')
for k in keys:
    cs = sorted(cols[k], key=lambda c: c['y'])
    print('  col %.0f:' % k)
    for i in range(len(cs)-1):
        a = max(p['y'] for p in cs[i]['pads'])
        b = min(p['y'] for p in cs[i+1]['pads'])
        print('     %s(y=%.1f) <-> %s(y=%.1f): %.2f mil' % (cs[i]['designator'], cs[i]['y'], cs[i+1]['designator'], cs[i+1]['y'], a-b))
    top = max(p['y'] for p in cs[-1]['pads']); bot = min(p['y'] for p in cs[0]['pads'])
    print('     board top headroom = %.2f mil, bottom headroom = %.2f mil' % (BOARD[3]-top, bot-BOARD[2]))
