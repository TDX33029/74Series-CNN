#!/usr/bin/env python3
"""Harden a concurrent plan into a legal one (offline, no EDA).

The negotiated-congestion phase produces a set of nets that is conflict-free in
the *soft* model but whose copper may overlap.  This tool converts it into a
legal plan using the hard model:

  1. load the plan and rebuild the ownership arrays; cells claimed by two
     different nets are marked -1 (conflict)
  2. rip up every net that owns a conflicted cell
  3. re-route those nets one by one in HARD mode (all other planned copper and
     all applied copper are obstacles)
  4. repeat until no conflicts remain or no progress
  5. audit the result analytically

Memory is bounded: the per-net mask cache is dropped after every net.
"""
import argparse
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model6 import NL
from router6 import Router6
import audit_plan

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/routing_batch/applied/B08-3_FC1/_after_cleanup.json'
BRIEF = ROOT + '/tools/routing_batch/deepseek_targets/B08-3_FC1_brief.json'
WORK = ROOT + '/tools/routing_batch/deepseek_b08_3'


def log(*a, **kw):
    kw.pop('flush', None)
    print(*a, flush=True, **kw)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--in', dest='inp', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--time', type=float, default=2400.0)
    ap.add_argument('--max-states', type=int, default=2000000)
    ap.add_argument('--rounds', type=int, default=8)
    args = ap.parse_args()

    t0 = time.time()
    t_end = t0 + args.time
    dump = json.load(open(BOARD, encoding='utf-8'))
    targets = list(json.load(open(BRIEF, encoding='utf-8'))['needs_unplanned'])
    plan = json.load(open(args.inp, encoding='utf-8'))
    r = Router6(dump, verbose=False)
    for e in plan:
        r.plan[e['net']] = {'width': e.get('width', 5.0),
                            'lines': e['lines'], 'vias': e['vias']}
    r.rebuild_new()
    log('loaded %d nets from %s' % (len(r.plan), args.inp))

    for rnd in range(args.rounds):
        conflicts = set()
        for l in range(NL):
            ys, xs = np.nonzero(r.new_owner_track[l] < 0)
            for y, x in zip(ys, xs):
                conflicts.add((l, int(y), int(x)))
        hot = set()
        for (l, y, x) in conflicts:
            pass
        # nets owning conflicted cells: find them from the plan footprints
        mov = {v: k for k, v in r.net_id.items()}
        hot = set()
        if conflicts:
            # a conflicted cell has -1; re-derive the participants from the
            # plan geometry by checking each net's line/via coverage there.
            cells = list(conflicts)
            cells.sort()
            # grid snap helper
            for net, p in r.plan.items():
                pass
            # simpler: mark each conflicted cell, then for each net test its
            # own footprint arrays (stamped alone) against those cells
            mask = np.zeros((NL, r.ny, r.nx), bool)
            for (l, y, x) in cells:
                mask[l, y, x] = True
            for net, p in list(r.plan.items()):
                tmp = np.zeros((NL, r.ny, r.nx), np.int16)
                for ln in p['lines']:
                    r.stamp_line(tmp[ln['Layer']], ln['X1'], ln['Y1'], ln['X2'],
                                 ln['Y2'], 5.0 + 5.98 + 4.0, 1)
                for (x, y) in p['vias']:
                    for l in range(NL):
                        r.stamp_disc(tmp[l], x, y, 12 + 5 + 5.98 + 4.0, 1)
                if (tmp.astype(bool) & mask).any():
                    hot.add(net)
        log('\n=== round %d: %d conflicted cells, %d nets to rip ===' %
            (rnd, len(conflicts), len(hot)))
        if not hot:
            log('no conflicts')
            break
        # rip up conflicted nets, order by fewest pads (cheap first)
        for net in sorted(hot, key=lambda n: (len(r.net_pads(n)), n)):
            r.drop_net(net)
        r.invalidate()
        # re-route, cheapest first, so the small nets survive
        todo = sorted(hot, key=lambda n: (len(r.net_pads(n)), n))
        gained = 0
        for i, net in enumerate(todo):
            if time.time() > t_end:
                log('time budget')
                break
            t1 = time.time()
            try:
                ok, why, st = r.route_net(net, max_states=args.max_states,
                                          hw=1.15, via_cost=130.0, root_tries=3)
            except Exception as ex:
                r.drop_net(net)
                ok, why = False, 'exc:%s' % ex
            log('  [%d/%d] %-32s %-4s %-12s %5.1fs' %
                (i + 1, len(todo), net.replace('/B08_S09_FC1/', ''),
                 'OK' if ok else 'FAIL', why, time.time() - t1))
            if ok:
                gained += 1
            else:
                r.drop_net(net)
        log('round %d: restored %d/%d, plan=%d' % (rnd, gained, len(todo), len(r.plan)))
        if gained == 0:
            break

    r.dump_plan(args.out)
    log('\nplan -> %s (%d nets)' % (args.out, len(r.plan)))
    arr = json.load(open(args.out, encoding='utf-8'))
    res = audit_plan.audit(dump, arr)
    log(json.dumps(res['summary'], indent=1))
    if res['clearance']:
        log('clearance violations: %d' % len(res['clearance']))
        for x in sorted(res['clearance'], key=lambda t: t[1])[:10]:
            log('  ', x)
    miss = [n for n in targets if n not in r.plan]
    log('MISSING %d: %s' % (len(miss),
                            ','.join(n.replace('/B08_S09_FC1/', '') for n in miss)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
