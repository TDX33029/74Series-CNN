#!/usr/bin/env python3
"""B06-2 routing driver with local rip-up rounds.

1) Routes all signal nets in a behavioural order (right LED/Q/R modules first,
   local links before long approaches, then buses, then mid-board two-pin nets).
2) For each failed net, rips up the routed nets whose copper sits in the
   escape/corridor box around the failed net's pads, retries it, then reroutes
   the ripped nets. Repeats up to --rounds times.
3) Emits the plan-apply JSON only for nets that actually routed.
"""
import argparse
import json
import sys
import time
from collections import Counter

sys.path.insert(0, 'tools/B06_batch/route_b062')
import manual_router2 as m


def box_counts(r, net, expand=110.0):
    pads = r.nets.get(net, [])
    if not pads:
        return Counter()
    x0 = min(p.x for p in pads) - expand
    x1 = max(p.x for p in pads) + expand
    y0 = min(p.y for p in pads) - expand
    y1 = max(p.y for p in pads) + expand
    ix0 = max(0, int((x0 - r.xmin) // m.STEP))
    ix1 = min(r.nx - 1, int((x1 - r.xmin) // m.STEP))
    iy0 = max(0, int((y0 - r.ymin) // m.STEP))
    iy1 = min(r.ny - 1, int((y1 - r.ymin) // m.STEP))
    cnt = Counter()
    for l in range(r.NL):
        arr = r.occ_track[l]
        for yy in range(iy0, iy1 + 1):
            base = yy * r.nx
            for xx in range(ix0, ix1 + 1):
                v = arr[base + xx]
                if v:
                    cnt[v] += 1
    names = {v: n for n, v in r.net_val.items()}
    return Counter({names[v]: c for v, c in cnt.items() if v in names and names[v] != net})


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--board', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--preview', default='')
    ap.add_argument('--rounds', type=int, default=4)
    ap.add_argument('--max-states', type=int, default=1500000)
    ap.add_argument('--rip-k', type=int, default=6)
    ap.add_argument('--verbose', action='store_true')
    args = ap.parse_args()

    dump = json.load(open(args.board, encoding='utf-8'))
    t0 = time.time()
    r = m.Router(dump)
    print('init %.1fs grid %dx%d' % (time.time() - t0, r.nx, r.ny), flush=True)
    g = r.net_order()
    nets = g['right'] + g['bus5'] + g['other_multi'] + g['global'] + g['two_long']
    print('nets', len(nets), 'groups', {k: len(v) for k, v in g.items()}, flush=True)

    failed = []
    t0 = time.time()
    for i, n in enumerate(nets):
        ok, why = r.route_net(n, max_states=args.max_states)
        if not ok:
            failed.append(n)
        if args.verbose or (i + 1) % 20 == 0:
            print('[%d/%d] %s %s tracks=%d vias=%d fail=%d' % (
                i + 1, len(nets), n, 'OK' if ok else 'FAIL:' + why,
                r.stats['tracks'], r.stats['vias'], len(failed)), flush=True)
    print('pass1 %.1fs routed=%d failed=%d' % (time.time() - t0, len(nets) - len(failed), len(failed)), flush=True)

    for rnd in range(1, args.rounds + 1):
        if not failed:
            break
        print('=== rip-up round %d: %d failed ===' % (rnd, len(failed)), flush=True)
        t0 = time.time()
        requeue = []
        still = []
        for n in failed:
            cnt = box_counts(r, n)
            cand = [x for x, c in cnt.most_common() if x not in ('GND', '+5V', '+VLED')]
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
        # reroute ripped nets
        requeue = list(dict.fromkeys(requeue))
        for n in requeue:
            if n in r.plan:
                continue
            ok, why = r.route_net(n, max_states=args.max_states)
            if not ok:
                still.append(n)
        failed = list(dict.fromkeys(still))
        print('round %d %.1fs routed=%d failed=%d tracks=%d vias=%d' % (
            rnd, time.time() - t0, len(r.plan), len(failed), r.stats['tracks'], r.stats['vias']), flush=True)

    n = r.dump_plan(args.out)
    print('plan nets %d -> %s' % (n, args.out), flush=True)
    if args.preview:
        r.preview(args.preview)
    print('FAILED %d: %s' % (len(failed), ','.join(failed)), flush=True)
    return 0 if not failed else 1


if __name__ == '__main__':
    sys.exit(main())
