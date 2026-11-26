#!/usr/bin/env python3
"""Coverage-guided parallel routing for B09-2_FC2 (pure offline).

Uses an observed per-net "routability" score (how many earlier independent runs
managed to route that net) to sort nets LEAST-flexible-first, then runs many
randomised variants of that order in parallel and keeps the plan with the most
nets.  A net that routed in >=1 independent run is provably routable; nets that
never routed in any run are reported as genuinely stuck.

Usage: python -I .../coverage_batch.py <board> <needs> <out.json> [jobs] [extra] [states]
"""
import json
import multiprocessing as mp
import os
import random
import sys
import time
from collections import Counter

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import router3 as R

# observed coverage from the earlier independent runs (10 random orders)
COVER = {
    '$3N10112': 8, '$3N10165': 4, '$3N10200': 10, '$3N10207': 10, '$3N10228': 7,
    '/B09_S09_FC2/FC_A2_3': 10, '/B09_S09_FC2/FC_A3_0': 10, '/B09_S09_FC2/FC_A3_6': 7,
    '/B09_S09_FC2/FC_ACC_LD': 7, '/B09_S09_FC2/FC_B1_3': 8, '/B09_S09_FC2/FC_B1_7': 10,
    '/B09_S09_FC2/FC_B2_7': 10, '/B09_S09_FC2/FC_B3_1': 10, '/B09_S09_FC2/FC_B3_5': 10,
    '/B09_S09_FC2/FC_B3_6': 8, '/B09_S09_FC2/FC_B3_7': 8, '/B09_S09_FC2/FC_B3_D6': 9,
    '/B09_S09_FC2/FC_BM4': 8, '/B09_S09_FC2/FC_BM5': 7, '/B09_S09_FC2/FC_BM7': 8,
    '/B09_S09_FC2/FC_P4_12': 10, '/B09_S09_FC2/FC_P4_13': 10, '/B09_S09_FC2/FC_P4_14': 10,
    '/B09_S09_FC2/FC_P4_15': 10, '/B09_S09_FC2/FC_P4_6': 10, '/B09_S09_FC2/FC_P4_7': 10,
    '/B09_S09_FC2/FC_P4_8': 10, '/B09_S09_FC2/FC_PSUM10': 2, '/B09_S09_FC2/FC_PSUM11': 10,
    '/B09_S09_FC2/FC_PSUM16': 10, '/B09_S09_FC2/FC_PSUM17': 2, '/B09_S09_FC2/FC_PSUM3': 8,
    '/B09_S09_FC2/FC_PSUM4': 6, '/B09_S09_FC2/FC_PSUM5': 10, '/B09_S09_FC2/FC_PSUM6': 10,
    '/B09_S09_FC2/FC_PSUM9': 7, '/B09_S09_FC2/FC_PSUM_C0': 8, '/B09_S09_FC2/FC_PSUM_C1': 6,
    '/B09_S09_FC2/FC_S12_10': 6, '/B09_S09_FC2/FC_S12_11': 4, '/B09_S09_FC2/FC_S12_16': 7,
    '/B09_S09_FC2/FC_S12_3': 8, '/B09_S09_FC2/FC_S12_4': 8, '/B09_S09_FC2/FC_S12_5': 8,
    '/B09_S09_FC2/FC_S12_6': 7, '/B09_S09_FC2/FC_S12_7': 8, '/B09_S09_FC2/FC_S12_8': 7,
    '/B09_S09_FC2/FC_S12_9': 7, '/B09_S09_FC2/FC_S34_0': 10, '/B09_S09_FC2/FC_S34_10': 6,
    '/B09_S09_FC2/FC_S34_11': 10, '/B09_S09_FC2/FC_S34_12': 5, '/B09_S09_FC2/FC_S34_13': 6,
    '/B09_S09_FC2/FC_S34_14': 10, '/B09_S09_FC2/FC_S34_15': 10, '/B09_S09_FC2/FC_S34_16': 10,
    '/B09_S09_FC2/FC_S34_2': 10, '/B09_S09_FC2/FC_S34_7': 10, '/B09_S09_FC2/FC_S34_8': 10,
    '/B09_S09_FC2/FC_SHIFT_EN': 10, 'CLK': 9, 'FC2_ACC19': 10, 'FC2_SAT_FLAG': 0,
}


def worker(args):
    wid, board, order, extra, max_states = args
    dump = json.load(open(board, encoding='utf-8'))
    r = R.Router3(dump, extra=extra)
    r.seed_plan(R.build_seed(dump, set(order)))
    t0 = time.time()
    failed = []
    for net in order:
        ok, why, st = r.route_net(net, max_states=max_states, time_limit=200.0)
        if not ok:
            failed.append(net)
    return (wid, len(r.plan), failed, r.stats['tracks'], r.stats['vias'],
            round(time.time() - t0, 1), dict(r.plan))


def main():
    board, needsf, out = sys.argv[1], sys.argv[2], sys.argv[3]
    jobs = int(sys.argv[4]) if len(sys.argv) > 4 else 10
    extra = float(sys.argv[5]) if len(sys.argv) > 5 else 0.0
    max_states = int(sys.argv[6]) if len(sys.argv) > 6 else 3000000
    needs = [n for n in json.load(open(needsf, encoding='utf-8')) if n]

    base = sorted(needs, key=lambda n: (COVER.get(n, 5), n))
    tasks = []
    for wid in range(jobs):
        rnd = random.Random(4242 + wid)
        # bucket the least flexible nets (coverage <= 8) and jitter only within
        # neighbouring ranks, so the essential ordering survives
        ordered = base[:]
        for i in range(len(ordered)):
            lo = max(0, i - 3)
            hi = min(len(ordered) - 1, i + 3)
            j = rnd.randint(lo, hi)
            if COVER.get(ordered[i], 5) == COVER.get(ordered[j], 5):
                ordered[i], ordered[j] = ordered[j], ordered[i]
        tasks.append((wid, board, ordered, extra, max_states))
    print('jobs=%d needs=%d  order head: %s' % (
        jobs, len(needs), ','.join(n.split('/')[-1] for n in base[:8])), flush=True)

    t0 = time.time()
    best = None
    cover = Counter()
    with mp.Pool(processes=jobs) as pool:
        for res in pool.imap_unordered(worker, tasks):
            wid, n, failed, tr, vi, secs, plan = res
            for nn in plan:
                cover[nn] += 1
            print('  wid=%2d nets=%d failed=%d tracks=%d vias=%d %.0fs' % (
                wid, n, len(failed), tr, vi, secs), flush=True)
            if best is None or n > best[1]:
                best = (wid, n, plan, failed)
    print('best wid=%d nets=%d in %.0fs' % (best[0], best[1], time.time() - t0), flush=True)
    out_plan = [{'net': k, 'width': R.TRACK_W, 'lines': v['lines'], 'vias': v['vias'],
                 'failed': False} for k, v in best[2].items()]
    out_plan.sort(key=lambda e: e['net'])
    json.dump(out_plan, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    missing = [n for n in needs if n not in best[2]]
    print('wrote %s: %d nets; missing %d: %s' % (
        out, len(out_plan), len(missing), ','.join(n.split('/')[-1] for n in missing)), flush=True)
    json.dump({'best_wid': best[0], 'best_nets': best[1], 'missing': missing,
               'coverage_this_batch': dict(cover)},
              open(os.path.splitext(out)[0] + '_cover.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
