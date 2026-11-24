#!/usr/bin/env python3
"""Offline targeted router: seed already-good copper as obstacles, route only
the nets that DRC reports as still unconnected.

Built on manual_router2 (5 mil grid A*, 6 layers, H/V/45 + vias). No editor
access, no autorouter. Emits a plan-apply JSON array.

Usage:
  python -I tools/routing_batch/route_targeted.py \
      --board <board.json> --needs <needs.json> --out <plan.json> \
      [--rounds 3] [--max-states 1500000]

<needs.json> is a JSON array of net names (use board_index[].signal_nets).
"""
import argparse
import json
import os
import sys

sys.path.insert(0, 'tools/B06_batch/route_b062')
import manual_router2 as m
from route_driver import box_counts

LAYERS = [1, 2, 15, 16, 17, 18]


def build_seed(dump, targets):
    """All existing copper of nets NOT in targets becomes protected obstacle."""
    nets = {}
    copper = dump.get('copper') or {}

    def ent(net):
        return nets.setdefault(net, {"net": net, "width": 10,
                                     "lines": [], "vias": []})

    for ln in copper.get('lines') or []:
        net = (ln.get('net') or '').strip()
        if not net or net in targets or ln.get('layer') not in LAYERS:
            continue
        ent(net)["lines"].append({
            "Layer": LAYERS.index(ln['layer']),
            "X1": ln['startX'], "Y1": ln['startY'],
            "X2": ln['endX'], "Y2": ln['endY']})
    for v in copper.get('vias') or []:
        net = (v.get('net') or '').strip()
        if not net or net in targets:
            continue
        ent(net)["vias"].append([v['x'], v['y']])
    return [e for e in nets.values() if e['lines'] or e['vias']]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--board', required=True)
    ap.add_argument('--needs', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--rounds', type=int, default=3)
    ap.add_argument('--max-states', type=int, default=1500000)
    ap.add_argument('--rip-k', type=int, default=6)
    ap.add_argument('--preview', default='')
    ap.add_argument('--verbose', action='store_true')
    args = ap.parse_args()

    dump = json.load(open(args.board, encoding='utf-8'))
    requested = [n for n in json.load(open(args.needs, encoding='utf-8')) if n]
    pad_nets = {p.get('net') for c in dump.get('components', [])
                for p in (c.get('pads') or [])}
    targets = [n for n in dict.fromkeys(requested) if n in pad_nets]

    seed = build_seed(dump, set(targets))
    r = m.Router(dump)
    nseed = r.seed_plan(seed)
    print('seeded %d copper objects, protected %d nets; targets %d' %
          (nseed, len(r.protected), len(targets)), flush=True)

    failed = []
    import time
    t0 = time.time()
    for i, net in enumerate(targets):
        ok, why = r.route_net(net, max_states=args.max_states)
        if not ok:
            failed.append(net)
        if args.verbose or (i + 1) % 10 == 0 or not ok:
            print('[%d/%d] %s %s tracks=%d vias=%d fail=%d' %
                  (i + 1, len(targets), net, 'OK' if ok else 'FAIL:' + why,
                   r.stats['tracks'], r.stats['vias'], len(failed)), flush=True)
    print('pass1 %.1fs routed=%d failed=%d' %
          (time.time() - t0, len(targets) - len(failed), len(failed)), flush=True)

    for rnd in range(1, args.rounds + 1):
        if not failed:
            break
        requeue, still = [], []
        for net in failed:
            cnt = box_counts(r, net)
            cand = [x for x, c in cnt.most_common()
                    if x not in ('GND', '+5V', '+VLED')
                    and x not in r.protected and x in targets]
            ripped = []
            for b in cand[:args.rip_k]:
                if b in r.plan:
                    r.remove_net(b)
                    ripped.append(b)
            ok, why = r.route_net(net, max_states=args.max_states)
            if ok:
                requeue.extend(ripped)
            else:
                still.append(net)
                requeue.extend(ripped)
        for net in list(dict.fromkeys(requeue)):
            if net in r.plan:
                continue
            if not r.route_net(net, max_states=args.max_states)[0]:
                still.append(net)
        failed = list(dict.fromkeys(still))
        print('round %d plan=%d failed=%d' % (rnd, len(r.plan), len(failed)),
              flush=True)

    n = r.dump_plan(args.out)
    print('plan nets %d -> %s' % (n, args.out), flush=True)
    print('FAILED %d: %s' % (len(failed), ','.join(failed)), flush=True)
    if args.preview:
        r.preview(args.preview)
    return 0 if not failed else 1


if __name__ == '__main__':
    sys.exit(main())
