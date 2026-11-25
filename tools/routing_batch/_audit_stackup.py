#!/usr/bin/env python3
import glob
import json
import os

up = json.load(open('tools/routing_batch/stackup_upgrades.json', encoding='utf-8'))
upgraded = {x[0] for x in up if x[3]}

print('=== plans with inner layers but board copperLayers==2 (not upgraded) ===')
risk = []
for pf in glob.glob('tools/routing_batch/plans/*/plan_fixed.json'):
    n = os.path.basename(os.path.dirname(pf))
    plan = json.load(open(pf, encoding='utf-8'))
    has_inner = any(l.get('Layer', 0) >= 2 for e in plan for l in e.get('lines', []))
    dp = os.path.join('tools/routing_batch/data', n + '.json')
    cl = None
    if os.path.exists(dp):
        cl = json.load(open(dp, encoding='utf-8')).get('copperLayers')
    if has_inner and cl == 2 and n not in upgraded:
        risk.append((n, cl, len(plan)))
for n, cl, nn in sorted(risk):
    print(' RISK', n, 'copperLayers', cl, 'nets', nn)
print('total risk boards', len(risk))

print('\n=== B09-3 plan inner stats ===')
plan = json.load(open('tools/routing_batch/plans/B09-3_FC2/plan_fixed.json', encoding='utf-8'))
inner_nets, inner_lines, outer_lines = set(), 0, 0
for e in plan:
    for l in e['lines']:
        if l.get('Layer', 0) >= 2:
            inner_nets.add(e['net']); inner_lines += 1
        else:
            outer_lines += 1
print('total nets', len(plan), 'inner nets', len(inner_nets),
      'inner lines', inner_lines, 'outer lines', outer_lines)
