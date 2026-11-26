#!/usr/bin/env python3
"""Prepare offline planning briefs for boards with the most residual nets.

For each target board: current final DRC residual signal net list, baseline
dump path, needs.json path, and the current applied plan coverage. DeepSeek
planners will use these to produce a new plan; we compare planned coverage to
these current values before authorizing any EDA application.
"""
import json
import os
from collections import Counter

BASE = 'tools/routing_batch'
PWR = {'GND', '+5V', '+VLED'}
# authoritative final DRC priority
CANDS = ('_rolledback_drc.json', '_final_cleanup2_drc.json',
         '_final_cleanup_fix_drc.json', '_final_cleanup_drc.json',
         '_final_fix_drc.json', '_final_chunks_drc.json', '_final_drc.json')

# residual ranking from prior analysis (excluding boards in active rework)
TARGETS = ['B09-2_FC2', 'B08-3_FC1', 'B09-3_FC2', 'B06-2_CONV2',
           'B10-1_ARGMAX', 'B08-5_FC1', 'B08-2_FC1', 'B10-2_ARGMAX',
           'B09-1_FC2', 'B04-3_CONV1']

outdir = os.path.join(BASE, 'deepseek_targets')
os.makedirs(outdir, exist_ok=True)
manifest = []
for n in TARGETS:
    d = os.path.join(BASE, 'applied', n)
    final = next((f for f in CANDS if os.path.exists(os.path.join(d, f))), None)
    if not final:
        continue
    x = json.load(open(os.path.join(d, final), encoding='utf-8'))
    c = Counter(v.get('net') for v in x['violations']
                if v.get('net') and v.get('net') not in PWR)
    applied_plan = os.path.join(BASE, 'plans', n, 'plan_fixed.json')
    if not os.path.exists(applied_plan):
        applied_plan = os.path.join(BASE, 'plans', n, 'plan.json')
    plan = json.load(open(applied_plan, encoding='utf-8'))
    plan_nets = sorted({e['net'] for e in plan})
    needs_p = os.path.join(BASE, 'plans', n, 'needs.json')
    needs = json.load(open(needs_p, encoding='utf-8')) if os.path.exists(needs_p) else []
    brief = {
        'board': n,
        'current_residual_points': sum(c.values()),
        'current_residual_nets': dict(c),
        'residual_net_count': len(c),
        'applied_plan_nets': len(plan_nets),
        'needs_nets': len(needs),
        'needs_unplanned': sorted(set(needs) - set(plan_nets)),
        'baseline_dump': os.path.join(BASE, 'data', n + '.json'),
        'current_final_drc': os.path.join(d, final),
        'applied_plan': applied_plan,
        'needs_file': needs_p,
    }
    p = os.path.join(outdir, n + '_brief.json')
    json.dump(brief, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    manifest.append({'board': n, 'brief': p,
                     'residual_points': brief['current_residual_points'],
                     'residual_nets': brief['residual_net_count'],
                     'needs_unplanned': len(brief['needs_unplanned'])})
    print('%-16s residual %4d pts / %3d nets; plan %3d; needs %3d; unplanned %3d' % (
        n, brief['current_residual_points'], brief['residual_net_count'],
        len(plan_nets), len(needs), len(brief['needs_unplanned'])))
json.dump(manifest, open(os.path.join(outdir, 'manifest.json'), 'w',
                         encoding='utf-8'), ensure_ascii=False, indent=1)
print('\nwrote', len(manifest), 'briefs to', outdir)
