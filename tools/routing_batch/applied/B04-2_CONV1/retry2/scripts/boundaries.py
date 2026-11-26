#!/usr/bin/env python3
"""Per-boundary actual minimum TH-pad gap + violation counts (validated oracle)."""
import json, sys, math, collections
sys.path.insert(0, 'tools/routing_batch/applied/B04-2_CONV1/retry2/scripts')
from pmodel import geom, gap_mil

DUMP = sys.argv[1]; G = float(sys.argv[2]) if len(sys.argv) > 2 else 5.984
dump = json.load(open(DUMP, encoding='utf-8'))
def gb(g):
    if g[0] == 'rect': hw, hh = g[3]/2, g[4]/2
    else: hw, hh = g[3]/2+g[5], g[4]/2+g[5]
    return g[1]-hw, g[2]-hh, g[1]+hw, g[2]+hh
def mk(g):
    if g[0] == 'rect': return {'width': g[3], 'height': g[4], 'x': g[1], 'y': g[2], 'shape': ['RECT']}
    return {'width': 2*g[5]+g[3], 'height': 2*g[5]+g[4], 'x': g[1], 'y': g[2], 'shape': ['OVAL']}

def prefix(des):
    if des.startswith('U'):
        c = next(c for c in dump['components'] if c['designator'] == des)
        return 'col%d' % int(round(c['x']/5.0)*5)
    if des.startswith('J'): return 'J20302'
    return 'LED'

pads = []
for c in dump['components']:
    for p in c.get('pads') or []:
        if p.get('layer') != 12: continue
        g = geom(p)
        r = (max(g[3],g[4])/2) if g[0]=='rect' else (max(g[3],g[4])/2+g[5])
        pads.append(dict(g=g, des=c['designator'], net=p.get('net') or '', num=p['padNumber'], r=r,
                         side=prefix(c['designator'])))
pads.sort(key=lambda a: a['g'][1])
N = len(pads)
per = collections.defaultdict(lambda: [1e9, 0, set()])
for i in range(N):
    a = pads[i]
    for j in range(i+1, N):
        b = pads[j]
        if b['g'][1]-a['g'][1] > a['r']+b['r']+60: break
        if abs(b['g'][2]-a['g'][2]) > a['r']+b['r']+60: continue
        if a['net'] and a['net'] == b['net']: continue
        if a['side'] == b['side']: continue
        g = gap_mil(mk(a['g']), mk(b['g']))
        if g > 40: continue
        k = tuple(sorted((a['side'], b['side'])))
        e = per[k]
        if g < e[0]: e[0] = g
        if g < G: e[1] += 1
        e[2].add(k)

order = ['J20302', 'col370', 'col760', 'col1130', 'col1485', 'col2005', 'col2695', 'col3220', 'col3585', 'LED']
print('%-22s %10s %8s %10s' % ('boundary', 'min gap', 'viol', 'needs +mil'))
tot_need = 0
for i in range(len(order)-1):
    k = tuple(sorted((order[i], order[i+1])))
    if k in per:
        gap, n, _ = per[k]
        need = max(0.0, G-gap) if n else 0.0
        print('%-22s %10.3f %8d %10.2f' % ('%s|%s' % k, gap, n, need))
        if n: tot_need += need
print('\ntotal violations: %d' % sum(v[1] for v in per.values()))
print('sum of per-boundary "needs": %.2f mil  (each boundary must be fixed independently)' % tot_need)
