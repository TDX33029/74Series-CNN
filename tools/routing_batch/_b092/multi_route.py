#!/usr/bin/env python3
"""Parallel multi-order / multi-seed router driver for B09-2_FC2 (pure offline).

Spawns N worker processes, each of which runs Router3 with a different net order
and/or start seed, and keeps the best plan (most nets routed).  Also supports a
"repair" mode: take a plan, rip up the nets that block a failed net, and retry.

Usage:
  python -I tools/routing_batch/_b092/multi_route.py --board <board> --needs <needs> \
      --out <plan> [--jobs 8] [--extra 0.0] [--max-states 3000000] [--seed 0]
"""
import argparse
import json
import multiprocessing as mp
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import router3 as R


def order_nets(r, nets, mode, seed=0):
    rnd = random.Random(seed)
    info = []
    for n in nets:
        pads = [p for p in r.nets.get(n, []) if p.net == n]
        xs = [p.x for p in pads]
        ys = [p.y for p in pads]
        span = ((max(xs) - min(xs)) ** 2 + (max(ys) - min(ys)) ** 2) ** 0.5
        # escape options of the most constrained pad
        esc = min(r.pad_escape_count(p) for p in pads) if pads else 0
        info.append((n, len(pads), span, esc))
    if mode == 'hard':
        info.sort(key=lambda t: (-t[1], -t[2]))
    elif mode == 'span':
        info.sort(key=lambda t: (-t[2], -t[1]))
    elif mode == 'tight':
        # most-constrained-ness first: few escape options, then long
        info.sort(key=lambda t: (t[3], -t[2], -t[1]))
    elif mode == 'tight_long':
        info.sort(key=lambda t: (t[3], -t[2]))
    elif mode == 'random':
        rnd.shuffle(info)
    elif mode == 'random_hard':
        info.sort(key=lambda t: (-t[1], -t[2]))
        # random tie-break by shuffling the whole list a bit
        for i in range(len(info) - 1, 0, -1):
            j = rnd.randint(max(0, i - 6), i)
            info[i], info[j] = info[j], info[i]
    elif mode == 'short':
        info.sort(key=lambda t: (t[2], t[1]))
    elif mode == 'revspan':
        info.sort(key=lambda t: (t[2], t[1]))
    else:
        info.sort(key=lambda t: t[0])
    return [t[0] for t in info]


def worker(args):
    (wid, board, nets, extra, max_states, mode, seed, obst) = args
    dump = json.load(open(board, encoding='utf-8'))
    r = R.Router3(dump, extra=extra)
    r.seed_plan(R.build_seed(dump, set(nets)))
    if obst:
        r.add_point_obstacles([tuple(p) for p in obst])
    order = order_nets(r, nets, mode, seed)
    t0 = time.time()
    failed = []
    for i, net in enumerate(order):
        ok, why, st = r.route_net(net, max_states=max_states, time_limit=180.0)
        if not ok:
            failed.append((net, why))
    # rip-up retries for failures
    rounds = 2
    for rnd in range(rounds):
        if not failed:
            break
        still = []
        for net, why in failed:
            pads = [p for p in r.nets.get(net, []) if p.net == net]
            if not pads:
                still.append((net, why))
                continue
            x0 = min(p.x for p in pads) - 100
            x1 = max(p.x for p in pads) + 100
            y0 = min(p.y for p in pads) - 100
            y1 = max(p.y for p in pads) + 100
            ix0 = max(0, int((x0 - r.xmin) // R.STEP))
            ix1 = min(r.nx - 1, int((x1 - r.xmin) // R.STEP))
            iy0 = max(0, int((y0 - r.ymin) // R.STEP))
            iy1 = min(r.ny - 1, int((y1 - r.ymin) // R.STEP))
            import numpy as np
            cnt = {}
            for l in range(R.NL):
                blk = r.occ_track[l].reshape(r.ny, r.nx)[iy0:iy1 + 1, ix0:ix1 + 1]
                for v in np.unique(blk):
                    if v:
                        cnt[int(v)] = cnt.get(int(v), 0) + 1
            name = {v: n for n, v in r.net_val.items()}
            cand = [name[v] for v, c in sorted(cnt.items(), key=lambda kv: -kv[1])
                    if v in name and name[v] in r.plan and name[v] not in r.protected]
            ripped = []
            for c in cand[:4]:
                if r.remove_net(c):
                    ripped.append(c)
            ok, why2, st = r.route_net(net, max_states=max_states, time_limit=180.0)
            if ok:
                for x in ripped:
                    if x not in r.plan:
                        o2, w2, _ = r.route_net(x, max_states=max_states, time_limit=180.0)
                        if not o2:
                            still.append((x, w2))
            else:
                still.append((net, why2))
                for x in ripped:
                    if x not in r.plan:
                        o2, w2, _ = r.route_net(x, max_states=max_states, time_limit=180.0)
                        if not o2:
                            still.append((x, w2))
        seen = set()
        failed = []
        for n, w in still:
            if n in seen:
                continue
            seen.add(n)
            if n not in r.plan:
                failed.append((n, w))
    plan = {n: d for n, d in r.plan.items()}
    return (wid, mode, seed, plan, len(plan), failed,
            {'tracks': r.stats['tracks'], 'vias': r.stats['vias'],
             'secs': round(time.time() - t0, 1)})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--board', required=True)
    ap.add_argument('--needs', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--jobs', type=int, default=8)
    ap.add_argument('--extra', type=float, default=0.0)
    ap.add_argument('--max-states', type=int, default=3000000)
    ap.add_argument('--modes', default='tight,tight_long,hard,span,short')
    ap.add_argument('--seeds', default='0,1,2')
    ap.add_argument('--obstacles', default='')
    ap.add_argument('--keep-best', default='')
    args = ap.parse_args()

    dump = json.load(open(args.board, encoding='utf-8'))
    nets = [n for n in json.load(open(args.needs, encoding='utf-8')) if n]
    obst = []
    if args.obstacles:
        obst = json.load(open(args.obstacles, encoding='utf-8'))

    modes = args.modes.split(',')
    seeds = [int(s) for s in args.seeds.split(',')]
    tasks = []
    wid = 0
    for m in modes:
        for s in (seeds if m.startswith('random') or m in ('span', 'short', 'hard') else [seeds[0]]):
            tasks.append((wid, args.board, nets, args.extra, args.max_states, m, s, obst))
            wid += 1
    # shuffle so the parallel start is not biased
    random.Random(7).shuffle(tasks)
    print('tasks=%d jobs=%d' % (len(tasks), args.jobs), flush=True)
    t0 = time.time()
    best = None
    results = []
    with mp.Pool(processes=args.jobs) as pool:
        for res in pool.imap_unordered(worker, tasks):
            wid, mode, seed, plan, n, failed, st = res
            results.append((n, mode, seed, st, [f[0] for f in failed]))
            print('  done wid=%2d mode=%-10s seed=%d plan=%d failed=%d tracks=%d vias=%d %.0fs'
                  % (wid, mode, seed, n, len(failed), st['tracks'], st['vias'], st['secs']), flush=True)
            if best is None or n > best[3]:
                best = (wid, mode, seed, n, plan, failed, st)
    print('best plan=%d mode=%s seed=%d (%.0fs total)' % (best[3], best[1], best[2], time.time() - t0), flush=True)
    out = [{'net': k, 'width': R.TRACK_W, 'lines': v['lines'], 'vias': v['vias'], 'failed': False}
           for k, v in best[4].items()]
    out.sort(key=lambda e: e['net'])
    json.dump(out, open(args.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('wrote %s (%d nets)' % (args.out, len(out)), flush=True)
    if best[5]:
        print('FAILED %d:' % len(best[5]), flush=True)
        for n, w in best[5]:
            print('  %-42s %s' % (n, w))
    summary = {'best': {'mode': best[1], 'seed': best[2], 'nets': best[3],
                        'stats': best[6]}, 'all': results}
    base = os.path.splitext(args.out)[0]
    with open(base + '_summary.json', 'w', encoding='utf-8') as f:
        json.dump(summary, f, ensure_ascii=False, indent=1)
    return 0 if not best[5] else 1


if __name__ == '__main__':
    sys.exit(main())
