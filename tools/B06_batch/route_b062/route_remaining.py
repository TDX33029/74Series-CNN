#!/usr/bin/env python3
"""Route the remaining B06-2 signal nets on top of the already-applied right-module copper.

Seeds the applied plan as protected obstacles, routes the rest with the same
A* router, runs local rip-up rounds (never touching protected/已落地 nets), and
emits a plan for only the new nets.
"""
import argparse
import json
import sys
import time
from collections import Counter

sys.path.insert(0, 'tools/B06_batch/route_b062')
import manual_router2 as m
from route_driver import box_counts


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--board', required=True)
    ap.add_argument('--seed', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--preview', default='')
    ap.add_argument('--rounds', type=int, default=5)
    ap.add_argument('--max-states', type=int, default=1500000)
    ap.add_argument('--rip-k', type=int, default=6)
    ap.add_argument('--verbose', action='store_true')
    args = ap.parse_args()

    dump = json.load(open(args.board, encoding='utf-8'))
    seed = json.load(open(args.seed, encoding='utf-8'))
    t0 = time.time()
    r = m.Router(dump)
    nseed = r.seed_plan(seed)
    print('init %.1fs seeded %d copper objects, protected %d nets' % (
        time.time() - t0, nseed, len(r.protected)), flush=True)

    allsig = [n for n in r.nets if n not in ('GND', '+5V', '+VLED') and len(r.nets[n]) >= 2]
    remaining = [n for n in allsig if n not in r.protected]
    print('remaining nets', len(remaining), flush=True)

    # constrained first: the right-module leftovers, then buses, then long 2-pin
    right_left = [n for n in remaining if max(p.x for p in r.nets[n]) > 3400]
    bus5 = [n for n in remaining if len(r.nets[n]) == 5 and n not in right_left]
    multi = [n for n in remaining if len(r.nets[n]) >= 3 and n not in right_left and n not in bus5]
    two = [(max(p.x for p in r.nets[n]) - min(p.x for p in r.nets[n]), n)
           for n in remaining if n not in right_left and n not in bus5 and n not in multi]
    two.sort(reverse=True)
    two = [n for _, n in two]
    order = right_left + bus5 + multi + two
    print('order right_left=%d bus5=%d multi=%d two=%d' % (
        len(right_left), len(bus5), len(multi), len(two)), flush=True)

    failed = []
    t0 = time.time()
    for i, n in enumerate(order):
        ok, why = r.route_net(n, max_states=args.max_states)
        if not ok:
            failed.append(n)
        if args.verbose or (i + 1) % 10 == 0:
            print('[%d/%d] %s %s tracks=%d vias=%d fail=%d' % (
                i + 1, len(order), n, 'OK' if ok else 'FAIL:' + why,
                r.stats['tracks'], r.stats['vias'], len(failed)), flush=True)
    print('pass1 %.1fs routed=%d failed=%d' % (
        time.time() - t0, len(order) - len(failed), len(failed)), flush=True)

    for rnd in range(1, args.rounds + 1):
        if not failed:
            break
        print('=== rip-up round %d: %d failed ===' % (rnd, len(failed)), flush=True)
        t0 = time.time()
        requeue, still = [], []
        for n in failed:
            cnt = box_counts(r, n)
            cand = [x for x, c in cnt.most_common()
                    if x not in ('GND', '+5V', '+VLED') and x not in r.protected]
            ripped = []
            for b in cand[:args.rip_k]:
                if b in r.plan:
                    r.remove_net(b)
                    ripped.append(b)
            ok, why = r.route_net(n, max_states=args.max_states)
            if ok:
                print('  RIP-OK %s (ripped %s)' % (n, ','.join(ripped)), flush=True)
                requeue.extend(ripped)
            else:
                print('  RIP-FAIL %s (%s) ripped=%s' % (n, why, ','.join(ripped)), flush=True)
                still.append(n)
                requeue.extend(ripped)
        for n in list(dict.fromkeys(requeue)):
            if n in r.plan:
                continue
            ok, why = r.route_net(n, max_states=args.max_states)
            if not ok:
                still.append(n)
        failed = list(dict.fromkeys(still))
        print('round %d %.1fs plan=%d failed=%d tracks=%d vias=%d' % (
            rnd, time.time() - t0, len(r.plan), len(failed), r.stats['tracks'], r.stats['vias']), flush=True)

    n = r.dump_plan(args.out)
    print('plan nets %d -> %s' % (n, args.out), flush=True)
    if args.preview:
        r.preview(args.preview)
    print('FAILED %d: %s' % (len(failed), ','.join(failed)), flush=True)
    return 0 if not failed else 1


if __name__ == '__main__':
    sys.exit(main())
