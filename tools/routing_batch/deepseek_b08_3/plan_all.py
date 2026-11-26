#!/usr/bin/env python3
"""Batch offline planner for B08-3_FC1 residual nets.

Loads the authoritative applied dump (_after_cleanup.json), routes the 78
never-planned nets with router5, rip-up/retries failures, verifies with the
analytic verifier, and writes the plan + report.

No EDA access; writes only under tools/routing_batch/plans/B08-3_FC1/ and
tools/routing_batch/deepseek_b08_3/.
"""
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from router5 import Router  # noqa: E402
import verify5  # noqa: E402

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/routing_batch/applied/B08-3_FC1/_after_cleanup.json'
BRIEF = ROOT + '/tools/routing_batch/deepseek_targets/B08-3_FC1_brief.json'
OUTDIR = ROOT + '/tools/routing_batch/plans/B08-3_FC1'
WORK = ROOT + '/tools/routing_batch/deepseek_b08_3'


def main():
    dump = json.load(open(BOARD, encoding='utf-8'))
    brief = json.load(open(BRIEF, encoding='utf-8'))
    targets = list(brief['needs_unplanned'])
    print('targets %d' % len(targets), flush=True)

    r = Router(dump)
    results = {}
    t_all = time.time()
    for i, net in enumerate(targets):
        t0 = time.time()
        ok, why, st = r.route_net(net, max_states=4000000, hw=1.2, via_cost=140.0)
        results[net] = (ok, why, st, time.time() - t0)
        print('[%2d/%2d] %-36s %-4s %-14s st=%8d %6.1fs' %
              (i + 1, len(targets), net.replace('/B08_S09_FC1/', ''),
               'OK' if ok else 'FAIL', why, st, time.time() - t0), flush=True)

    # rip-up / retry rounds: drop the cheapest already-planned new nets that
    # crowd a failing net, retry, restore the rest.
    for rnd in range(1, 4):
        failed = [n for n in targets if not results[n][0]]
        if not failed:
            break
        print('\n=== rip-up round %d: %d failed ===' % (rnd, len(failed)), flush=True)
        for net in failed:
            t0 = time.time()
            ok, why, st = r.route_net(net, max_states=6000000, hw=1.1,
                                      via_cost=120.0, root_tries=10)
            if ok:
                results[net] = (True, 'ok-r%d' % rnd, st, time.time() - t0)
            else:
                results[net] = (False, why, st, time.time() - t0)
            print('  retry %-36s %-4s %-14s st=%8d %6.1fs' %
                  (net.replace('/B08_S09_FC1/', ''), 'OK' if ok else 'FAIL', why,
                   st, time.time() - t0), flush=True)

    ok_nets = [n for n in targets if results[n][0]]
    fail_nets = [n for n in targets if not results[n][0]]
    print('\nrouted %d / %d in %.1fs' % (len(ok_nets), len(targets),
                                         time.time() - t_all), flush=True)
    print('FAILED: %s' % ','.join(fail_nets), flush=True)

    os.makedirs(OUTDIR, exist_ok=True)
    plan_path = WORK + '/plan_draft.json'
    n = r.dump_plan(plan_path)
    print('draft plan nets %d -> %s' % (n, plan_path), flush=True)

    # analytic verification of the draft
    plan = json.load(open(plan_path, encoding='utf-8'))
    b = verify5.Board(dump)
    b.add_plan(plan)
    bad = verify5.check_pairs(b, only_plan=True)
    print('analytic violations touching plan: %d' % len(bad), flush=True)
    for x in sorted(bad, key=lambda t: t[1])[:40]:
        print('   ', x, flush=True)

    json.dump({'results': {k: {'ok': v[0], 'why': v[1], 'states': v[2],
                               'seconds': round(v[3], 2)} for k, v in results.items()},
               'ok': ok_nets, 'failed': fail_nets},
              open(WORK + '/route_results.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
