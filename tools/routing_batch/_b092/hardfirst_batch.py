#!/usr/bin/env python3
"""Launch N randomized 'hard-first' routing orders in parallel, keep the best
valid plan (pure offline).

Hard nets = the ones that keep failing because other traffic takes their
corridor.  Each worker puts all hard nets first (random permutation), then the
remaining nets in a randomised order, then rip-ups up to 2 rounds.
"""
import json
import multiprocessing as mp
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import router3 as R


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
            round(time.time() - t0, 1),
            {n: d for n, d in r.plan.items()})


def main():
    board, needsf, out = sys.argv[1], sys.argv[2], sys.argv[3]
    jobs = int(sys.argv[4]) if len(sys.argv) > 4 else 8
    extra = float(sys.argv[5]) if len(sys.argv) > 5 else 0.0
    max_states = int(sys.argv[6]) if len(sys.argv) > 6 else 3000000
    needs = [n for n in json.load(open(needsf, encoding='utf-8')) if n]

    # hard set: the nets that failed in previous runs (union of observed failures)
    hard = ['$3N10165', '$3N10200', '$3N10207', '$3N10228',
            '/B09_S09_FC2/FC_B1_7', '/B09_S09_FC2/FC_S12_10', 'FC2_SAT_FLAG',
            '/B09_S09_FC2/FC_PSUM17', '/B09_S09_FC2/FC_PSUM16',
            '/B09_S09_FC2/FC_PSUM11', '/B09_S09_FC2/FC_PSUM10',
            '/B09_S09_FC2/FC_A2_3', '/B09_S09_FC2/FC_PSUM_C0',
            '/B09_S09_FC2/FC_S34_14', '/B09_S09_FC2/FC_S34_15',
            '/B09_S09_FC2/FC_SHIFT_EN', 'FC2_ACC19', '/B09_S09_FC2/FC_B2_7',
            '/B09_S09_FC2/FC_A3_0', '/B09_S09_FC2/FC_B3_5']
    hard = [n for n in hard if n in needs]
    rest = [n for n in needs if n not in hard]
    tasks = []
    for wid in range(jobs):
        rnd = random.Random(1000 + wid)
        h = hard[:]
        rnd.shuffle(h)
        rr = rest[:]
        rnd.shuffle(rr)
        # keep connector nets early-ish in the tail: they are the densest area
        conn = [n for n in rr if n.startswith('/B09_S09_FC2/')]
        tasks.append((wid, board, h + rr, extra, max_states))
    print('jobs=%d needs=%d hard=%d' % (jobs, len(needs), len(hard)), flush=True)
    t0 = time.time()
    best = None
    from collections import Counter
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
    print('best wid=%d nets=%d total %.0fs' % (best[0], best[1], time.time() - t0), flush=True)
    out_plan = [{'net': k, 'width': R.TRACK_W, 'lines': v['lines'], 'vias': v['vias'],
                 'failed': False} for k, v in best[2].items()]
    out_plan.sort(key=lambda e: e['net'])
    json.dump(out_plan, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    missing = [n for n in needs if n not in best[2]]
    print('wrote %s: %d nets; missing %d: %s' % (
        out, len(out_plan), len(missing), ','.join(n.split('/')[-1] for n in missing)), flush=True)
    freq = sorted(cover.items(), key=lambda kv: -kv[1])
    json.dump({'best_wid': best[0], 'best_nets': best[1],
               'missing': missing, 'coverage': dict(freq)},
              open(os.path.splitext(out)[0] + '_cover.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.exit(main())
