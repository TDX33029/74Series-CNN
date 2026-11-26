#!/usr/bin/env python3
"""Targeted rip-up repair for a plan produced by router3 (pure offline).

For each net listed as still failing, try to make room:
  1. compute the set of nets whose copper blocks the free channels next to the
     failed net's pads (only plan nets, never protected applied copper);
  2. rip up only those, retry the failed net, then re-route everything that was
     ripped;
  3. accept the change only if the failed net routed AND all ripped nets re-routed
     (otherwise revert this attempt exactly).

Exact restore is guaranteed by re-seeding from the previous plan snapshot.

Usage:
  python -I tools/routing_batch/_b092/repair_plan.py --board <board> \
      --needs <needs> --plan <plan.json> --out <plan2.json> [--extra 0.0] \
      [--max-states 3000000] [--k 4] [--obstacles teardrops.json]
"""
import argparse
import json
import math
import os
import sys
from collections import Counter

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import router3 as R


def plan_to_entries(plan):
    return [{'net': e['net'], 'lines': [{'Layer': l['Layer'], 'X1': l['X1'], 'Y1': l['Y1'],
                                         'X2': l['X2'], 'Y2': l['Y2']} for l in e['lines']],
             'vias': [list(v) for v in e['vias']]} for e in plan]


def blockers_near(r, net, k=4):
    """Nets (of the current plan, not protected) whose copper sits in the box
    around this net's pads - ranked by number of occupied cells."""
    pads = [p for p in r.nets.get(net, []) if p.net == net]
    if not pads:
        return []
    pad_ids = set()
    own_t, _ = r.own(net)
    for p in pads:
        for l in p.layers:
            pad_ids |= own_t[l] | set()
    x0 = min(p.x for p in pads) - 130
    x1 = max(p.x for p in pads) + 130
    y0 = min(p.y for p in pads) - 130
    y1 = max(p.y for p in pads) + 130
    ix0 = max(0, int((x0 - r.xmin) // R.STEP))
    ix1 = min(r.nx - 1, int((x1 - r.xmin) // R.STEP))
    iy0 = max(0, int((y0 - r.ymin) // R.STEP))
    iy1 = min(r.ny - 1, int((y1 - r.ymin) // R.STEP))
    cnt = Counter()
    for l in range(R.NL):
        blk = r.occ_track[l].reshape(r.ny, r.nx)[iy0:iy1 + 1, ix0:ix1 + 1]
        vals, cts = np.unique(blk, return_counts=True)
        for v, c in zip(vals.tolist(), cts.tolist()):
            if v:
                cnt[int(v)] += c
    name = {v: n for n, v in r.net_val.items()}
    out = []
    for v, c in cnt.most_common():
        n = name.get(v)
        if not n or n == net:
            continue
        if n in r.protected:
            continue
        if n not in r.plan:
            continue
        out.append((n, c))
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--board', required=True)
    ap.add_argument('--needs', required=True)
    ap.add_argument('--plan', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--onboard', default='')
    ap.add_argument('--extra', type=float, default=0.0)
    ap.add_argument('--max-states', type=int, default=3000000)
    ap.add_argument('--k', type=int, default=4)
    ap.add_argument('--obstacles', default='')
    ap.add_argument('--rounds', type=int, default=6)
    ap.add_argument('--log', default='')
    args = ap.parse_args()

    dump = json.load(open(args.board, encoding='utf-8'))
    nets = [n for n in json.load(open(args.needs, encoding='utf-8')) if n]
    plan = json.load(open(args.plan, encoding='utf-8'))
    onboard = json.load(open(args.onboard, encoding='utf-8')) if args.onboard else nets
    obst = json.load(open(args.obstacles, encoding='utf-8')) if args.obstacles else None

    def build(snapshot):
        r = R.Router3(dump, extra=args.extra)
        r.seed_plan(R.build_seed(dump, set(nets)))
        if obst:
            r.add_point_obstacles([tuple(x) for x in obst])
        r.seed_plan(plan_to_entries(snapshot))
        r.protected -= {e['net'] for e in snapshot}      # these are rip-able
        return r

    snapshot = plan
    missing = [n for n in onboard if n not in {e['net'] for e in plan}]
    print('start: %d nets in plan, %d missing' % (len(plan), len(missing)), flush=True)
    for rnd in range(1, args.rounds + 1):
        if not missing:
            break
        print('--- round %d: %d missing' % (rnd, len(missing)), flush=True)
        progressed = False
        for net in list(missing):
            r = build(snapshot)
            cands = blockers_near(r, net, args.k)
            fixed = False
            for k in (1, 2, 3, args.k):
                if k > len(cands):
                    continue
                rip = [c[0] for c in cands[:k]]
                ok, why, st = r.route_net(net, max_states=args.max_states, time_limit=240.0)
                if not ok:
                    # rebuild clean, rip these, then retry
                    r = build(snapshot)
                    for c in rip:
                        r.remove_net(c)
                    ok, why, st = r.route_net(net, max_states=args.max_states, time_limit=240.0)
                else:
                    # net routed on top of everything: no rip needed
                    rip = []
                if not ok:
                    continue
                bad = []
                for c in rip:
                    o2, w2, _ = r.route_net(c, max_states=args.max_states, time_limit=240.0)
                    if not o2:
                        bad.append((c, w2))
                if bad:
                    print('  %-34s rip %d -> net ok but re-route failed %s'
                          % (net.split('/')[-1], len(rip), [b[0].split('/')[-1] for b in bad]), flush=True)
                    continue
                # commit
                newplan = [{'net': n, 'width': R.TRACK_W, 'lines': d['lines'], 'vias': d['vias'],
                            'failed': False} for n, d in r.plan.items()]
                snapshot = newplan
                missing = [n for n in missing if n not in r.plan]
                fixed = True
                progressed = True
                print('  FIXED %-32s by ripping %s' % (
                    net.split('/')[-1], ','.join(c.split('/')[-1] for c in rip) or '(none)'), flush=True)
                break
            if not fixed:
                print('  still failing %-30s' % net.split('/')[-1], flush=True)
        if not progressed:
            print('  no progress in round %d, stop' % rnd, flush=True)
            break

    snapshot.sort(key=lambda e: e['net'])
    json.dump(snapshot, open(args.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('wrote %s: %d nets, %d still missing: %s' % (
        args.out, len(snapshot), len(missing), ','.join(n.split('/')[-1] for n in missing)), flush=True)
    return 0 if not missing else 1


if __name__ == '__main__':
    sys.exit(main())
