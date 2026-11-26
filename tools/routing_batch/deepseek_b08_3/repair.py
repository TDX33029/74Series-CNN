#!/usr/bin/env python3
"""Rip-up repair from a clean base plan (offline, no EDA).

The router guarantees per-net legality by construction:
  * every terminal cell is inside a pad of that net (pad-hub),
  * the A* only steps on cells whose clearance masks exclude all foreign pads,
    all applied copper, and all other planned nets' footprints,
  * a via is only placed where all 6 layers are via-legal.
So a successful route_net() is already connected, pad-touching and clear.
This tool therefore does NOT re-audit per attempt; it audits once at the end.

Repair loop:
  for each missing net
    cands = planned nets whose footprint is near this net
    for k = 0..K, for each combo of k cands (capped)
      rip combo, route net
      if OK: re-route combo; keep if total >= best
      else: restore
"""
import argparse
import itertools
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model6 import NL, STEP
from router6 import Router6

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/routing_batch/applied/B08-3_FC1/_after_cleanup.json'
BRIEF = ROOT + '/tools/routing_batch/deepseek_targets/B08-3_FC1_brief.json'
WORK = ROOT + '/tools/routing_batch/deepseek_b08_3'


def log(*a):
    print(*a, flush=True)


def crowding(r, net, radius=260.0):
    pads = r.net_pads(net)
    x0 = min(p.x for p in pads) - radius
    x1 = max(p.x for p in pads) + radius
    y0 = min(p.y for p in pads) - radius
    y1 = max(p.y for p in pads) + radius
    ix0 = max(0, int((x0 - r.xmin) // STEP))
    ix1 = min(r.nx - 1, int((x1 - r.xmin) // STEP))
    iy0 = max(0, int((y0 - r.ymin) // STEP))
    iy1 = min(r.ny - 1, int((y1 - r.ymin) // STEP))
    ids = {}
    for l in range(NL):
        for arr in (r.new_owner_track[l], r.new_owner_via[l]):
            sub = arr[iy0:iy1 + 1, ix0:ix1 + 1]
            vals, cnt = np.unique(sub[sub > 0], return_counts=True)
            for v, c in zip(vals, cnt):
                ids[int(v)] = ids.get(int(v), 0) + int(c)
    name = {v: k for k, v in r.net_id.items()}
    out = [(c, name[oid]) for oid, c in ids.items()
           if oid in name and name[oid] != net and name[oid] in r.plan]
    out.sort()
    return [n for _, n in out]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--base', default=WORK + '/run_hubs.json')
    ap.add_argument('--out', default=WORK + '/plan_repaired.json')
    ap.add_argument('--k', type=int, default=3)
    ap.add_argument('--cand', type=int, default=7)
    ap.add_argument('--attempts', type=int, default=14)
    ap.add_argument('--time', type=float, default=2400.0)
    ap.add_argument('--max-states', type=int, default=2000000)
    args = ap.parse_args()

    t0 = time.time()
    t_end = t0 + args.time
    dump = json.load(open(BOARD, encoding='utf-8'))
    targets = list(json.load(open(BRIEF, encoding='utf-8'))['needs_unplanned'])
    base = json.load(open(args.base, encoding='utf-8'))
    r = Router6(dump, verbose=False)
    for e in base:
        r.plan[e['net']] = {'width': e.get('width', 5.0),
                            'lines': e['lines'], 'vias': e['vias']}
    r.rebuild_new()
    log('base %d nets from %s ; targets %d' % (len(r.plan), args.base, len(targets)))

    state = json.loads(json.dumps(r.plan))
    n_best = len(r.plan)
    for rnd in range(6):
        missing = [n for n in targets if n not in r.plan]
        if not missing:
            break
        if time.time() > t_end:
            log('time budget')
            break
        log('\n=== round %d: %d missing (best=%d) ===' % (rnd, len(missing), n_best))
        gained = 0
        for net in missing:
            if time.time() > t_end:
                break
            cands = crowding(r, net)[:args.cand]
            attempt = 0
            got = False
            for k in range(0, min(args.k, len(cands)) + 1):
                for combo in itertools.combinations(cands, k):
                    if attempt >= args.attempts or time.time() > t_end:
                        break
                    attempt += 1
                    r.plan = json.loads(json.dumps(state))
                    r.rebuild_new()
                    r.invalidate()
                    for n in combo:
                        r.drop_net(n)
                    try:
                        ok, why, st = r.route_net(net, max_states=args.max_states,
                                                  hw=1.15, via_cost=130.0,
                                                  root_tries=2)
                    except Exception as ex:
                        log('   exc %s %s' % (net, ex))
                        r.drop_net(net)
                        ok, why = False, 'exc'
                    if not ok:
                        r.drop_net(net)
                        continue
                    restored = []
                    for n in combo:
                        try:
                            o2 = r.route_net(n, max_states=args.max_states,
                                             hw=1.15, via_cost=130.0,
                                             root_tries=1)[0]
                        except Exception:
                            r.drop_net(n)
                            o2 = False
                        if o2:
                            restored.append(n)
                    if len(r.plan) > n_best:
                        log('  %-32s OK  rip=%s restored=%d/%d  nets=%d' %
                            (net.replace('/B08_S09_FC1/', ''),
                             ','.join(c.replace('/B08_S09_FC1/', '') for c in combo) or '-',
                             len(restored), len(combo), len(r.plan)))
                        state = json.loads(json.dumps(r.plan))
                        n_best = len(r.plan)
                        got = True
                        gained += 1
                        break
                    # equal-size trade not kept (keeps the loop monotone)
                if got:
                    break
            if not got:
                log('  %-32s still missing' % net.replace('/B08_S09_FC1/', ''))
                r.plan = json.loads(json.dumps(state))
                r.rebuild_new()
                r.invalidate()
        log('round %d gained %d ; best %d' % (rnd, gained, n_best))
        if not gained:
            break

    r.plan = json.loads(json.dumps(state))
    r.rebuild_new()
    r.dump_plan(args.out)
    missing = [n for n in targets if n not in r.plan]
    log('\nfinal %d nets -> %s' % (len(r.plan), args.out))
    log('MISSING %d: %s' % (len(missing),
                            ','.join(n.replace('/B08_S09_FC1/', '') for n in missing)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
