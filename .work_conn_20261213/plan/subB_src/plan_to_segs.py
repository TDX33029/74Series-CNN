# -*- coding: utf-8 -*-
"""Convert a plan JSON into the router's copper-loading text format."""
import json, sys
plan = json.load(open(sys.argv[1], encoding='utf-8'))
src = open('route_in.txt', encoding='utf-8').read().split('\n')
nnets = int(src[0].split()[1])
idof = {}
i = 1 + int(src[0].split()[0])
while i < len(src) and src[i].strip():
    h = src[i].split()
    idof[h[1]] = int(h[0])
    i += 2
out = []
out.append('%d' % nnets)
for e in plan:
    n = idof.get(e['net'])
    if n is None:
        continue
    if e['failed'] or not e['lines']:
        out.append('%d 0 0' % n)
        continue
    out.append('%d %d %d' % (n, len(e['lines']), len(e['vias'])))
    for l in e['lines']:
        out.append('%d %d %d %d %d' % (l['Layer'], round(l['X1'] * 10), round(l['Y1'] * 10),
                                       round(l['X2'] * 10), round(l['Y2'] * 10)))
    for v in e['vias']:
        out.append('%d %d' % (round(v[0] * 10), round(v[1] * 10)))
open(sys.argv[2], 'w', encoding='utf-8').write('\n'.join(out) + '\n')
print('wrote', sys.argv[2])
