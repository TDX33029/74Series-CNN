# -*- coding: utf-8 -*-
"""Compare two (plan, pads) pairs: routed count, segments, vias, copper length,
per-layer split.  usage: python compare.py planA padsA [planB padsB]"""
import json, math, sys, collections

def stats(planf, padsf):
    plan = json.load(open(planf, encoding='utf-8'))
    routed = [e for e in plan if not e['failed'] and e['lines']]
    segs = sum(len(e['lines']) for e in routed)
    vias = sum(len(e['vias']) for e in routed)
    length = sum(math.hypot(l['X2'] - l['X1'], l['Y2'] - l['Y1'])
                 for e in routed for l in e['lines'])
    lay = collections.Counter()
    for e in routed:
        for l in e['lines']:
            lay[l['Layer']] += 1
    # horizontal vs vertical share
    horiz = sum(abs(l['X2'] - l['X1']) for e in routed for l in e['lines'])
    return dict(routed=len(routed), segs=segs, vias=vias, length=length,
                horiz=horiz, lay=dict(sorted(lay.items())))

rows = []
for i in range(1, len(sys.argv), 2):
    pf = sys.argv[i]
    pads = sys.argv[i + 1] if i + 1 < len(sys.argv) else None
    st = stats(pf, pads)
    print('%-44s routed=%3d segs=%6d vias=%4d copper=%9.0f mil horiz=%9.0f mil'
          % (pf.split('/')[-1], st['routed'], st['segs'], st['vias'], st['length'], st['horiz']))
    print('   layers:', st['lay'])
    rows.append(st)
if len(rows) == 2:
    a, b = rows
    print('\nB vs A: copper %+.1f%%  horiz %+.1f%%  segs %+.1f%%  vias %+d'
          % (100 * (b['length'] - a['length']) / a['length'],
             100 * (b['horiz'] - a['horiz']) / a['horiz'],
             100 * (b['segs'] - a['segs']) / a['segs'], b['vias'] - a['vias']))
