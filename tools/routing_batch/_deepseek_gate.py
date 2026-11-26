#!/usr/bin/env python3
"""Application gate for a candidate DeepSeek plan.

Usage: python -I _deepseek_gate.py <board-dir-name> <plan.json> <current-dump.json>
Combines: check_plan2 overlap self-check, plan schema/layer/power checks,
and independent geometry collision screen against CURRENT copper.
Writes <plan-dir>/_gate_result.json and prints PASS/FAIL with reasons.
"""
import json, os, subprocess, sys
from collections import Counter

BASE = 'tools/routing_batch'
PWR = {'GND', '+5V', '+VLED'}
ALLOWED_LAYERS = {0, 1, 2, 3, 4, 5}

def main():
    board, plan_p, dump_p = sys.argv[1:4]
    plan = json.load(open(plan_p, encoding='utf-8'))
    dump = json.load(open(dump_p, encoding='utf-8'))
    reasons = []
    nets = [e.get('net') for e in plan]
    if len(nets) != len(set(nets)):
        reasons.append('duplicate_nets_in_plan')
    bad_pwr = [n for n in nets if n in PWR]
    if bad_pwr:
        reasons.append('power_nets_in_plan:%s' % ','.join(bad_pwr[:5]))
    failed = [e['net'] for e in plan if e.get('failed')]
    if failed:
        reasons.append('failed_entries:%d' % len(failed))
    layers = Counter(l['Layer'] for e in plan for l in e.get('lines', []))
    bad_layers = sorted(set(layers) - ALLOWED_LAYERS)
    if bad_layers:
        reasons.append('unexpected_plan_layers:%s' % bad_layers)
    if dump.get('copperLayers') != 6:
        reasons.append('board_not_6_layer:%s' % dump.get('copperLayers'))
    empty = [e['net'] for e in plan if not e.get('lines') and not e.get('vias')]
    if empty:
        reasons.append('empty_entries:%d' % len(empty))

    # overlap self-check
    cp = subprocess.run([sys.executable, '-I', os.path.join(BASE, '_selfcheck', 'check_plan2.py'), plan_p],
                        capture_output=True, text=True)
    overlap_ok = 'RESULT: PASS' in cp.stdout
    if not overlap_ok:
        reasons.append('check_plan2_overlap_fail')

    # independent collision screen
    out = os.path.splitext(plan_p)[0] + '_independent_collision.json'
    subprocess.run([sys.executable, '-I', os.path.join(BASE, '_deepseek_collision_check.py'),
                    plan_p, dump_p, out], capture_output=True, text=True, check=True)
    hits = json.load(open(out, encoding='utf-8'))['hits']
    hard = {k: v for k, v in hits.items() if k in ('track_track', 'via_track', 'via_via')}
    if hard:
        reasons.append('hard_collisions:%s' % json.dumps(hard))

    result = {'board': board, 'plan': plan_p, 'dump': dump_p,
              'nets': len(nets), 'lines': sum(len(e.get('lines', [])) for e in plan),
              'vias': sum(len(e.get('vias', [])) for e in plan),
              'layers': dict(layers), 'failed': len(failed), 'power_nets': len(bad_pwr),
              'check_plan2': 'PASS' if overlap_ok else 'FAIL',
              'collision_hits': hits, 'hard_collisions': hard,
              'verdict': 'PASS' if not reasons else 'FAIL', 'reasons': reasons}
    json.dump(result, open(os.path.join(os.path.dirname(plan_p), '_gate_result.json'), 'w',
                           encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(result, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()
