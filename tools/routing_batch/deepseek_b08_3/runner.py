#!/usr/bin/env python3
"""Resumable offline router for B08-3_FC1 residual nets.

* every successful net is checkpointed to disk immediately
* on restart it reloads the checkpoint and continues with the remaining nets
* several orderings can be tried; each run writes its own checkpoint

Usage:
  python -I runner.py --order short --out run_short.json
  python -I runner.py --order short --out run_short.json      # resumes
"""
import argparse
import json
import os
import random
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from router6 import Router6

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/routing_batch/applied/B08-3_FC1/_after_cleanup.json'
BRIEF = ROOT + '/tools/routing_batch/deepseek_targets/B08-3_FC1_brief.json'


def log(*a):
    print(*a, flush=True)


def load_plan(path):
    if not os.path.exists(path):
        return {}
    try:
        arr = json.load(open(path, encoding='utf-8'))
    except Exception:
        return {}
    out = {}
    for e in arr:
        if e.get('failed'):
            continue
        out[e['net']] = {'width': e.get('width', 5.0),
                         'lines': e['lines'], 'vias': e['vias']}
    return out


def order_nets(r, targets, mode, seed=0):
    info = {}
    for n in targets:
        pads = r.net_pads(n)
        xs = [p.x for p in pads]
        ys = [p.y for p in pads]
        span = (max(xs) - min(xs)) + (max(ys) - min(ys))
        h = 0
        for p in pads:
            h += len(r.pad_hub(n, p))
        info[n] = {'pads': len(pads), 'span': span, 'hubs': h}
    if mode == 'short':
        return sorted(targets, key=lambda n: (info[n]['span'], info[n]['pads'], n))
    if mode == 'pads_asc':
        return sorted(targets, key=lambda n: (info[n]['pads'], info[n]['span'], n))
    if mode == 'pads_desc':
        return sorted(targets, key=lambda n: (-info[n]['pads'], info[n]['span'], n))
    if mode == 'hubs':
        return sorted(targets, key=lambda n: (info[n]['hubs'], info[n]['pads'], n))
    if mode == 'random':
        rnd = random.Random(seed)
        lst = list(targets)
        rnd.shuffle(lst)
        return lst
    if mode == 'span_desc':
        return sorted(targets, key=lambda n: (-info[n]['span'], n))
    raise SystemExit('bad order ' + mode)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--order', default='short')
    ap.add_argument('--out', required=True)
    ap.add_argument('--seed', type=int, default=0)
    ap.add_argument('--time', type=float, default=3000.0)
    ap.add_argument('--max-states', type=int, default=2500000)
    ap.add_argument('--root-tries', type=int, default=4)
    ap.add_argument('--hw', type=float, default=1.15)
    ap.add_argument('--via-cost', type=float, default=130.0)
    args = ap.parse_args()

    t0 = time.time()
    t_end = t0 + args.time
    dump = json.load(open(BOARD, encoding='utf-8'))
    targets = list(json.load(open(BRIEF, encoding='utf-8'))['needs_unplanned'])
    r = Router6(dump, verbose=False)

    done = load_plan(args.out)
    for net, p in done.items():
        r.plan[net] = {'width': p['width'], 'lines': p['lines'], 'vias': p['vias']}
    if done:
        r.rebuild_new()
        log('resumed with %d nets from %s' % (len(done), args.out))

    order = order_nets(r, targets, args.order, args.seed)
    todo = [n for n in order if n not in done]
    log('order=%s seed=%d todo=%d' % (args.order, args.seed, len(todo)))

    for i, net in enumerate(todo):
        if time.time() > t_end:
            log('time budget reached')
            break
        ts = time.time()
        try:
            ok, why, st = r.route_net(net, max_states=args.max_states,
                                      hw=args.hw, via_cost=args.via_cost,
                                      root_tries=args.root_tries)
        except Exception as e:
            log('EXC %s %s' % (net, e))
            r.drop_net(net)
            ok, why, st = False, 'exc', 0
        dt = time.time() - ts
        log('[%2d/%2d] %-36s %-4s %-12s st=%8d %5.1fs' %
            (i + 1, len(todo), net.replace('/B08_S09_FC1/', ''),
             'OK' if ok else 'FAIL', why, st, dt))
        r.dump_plan(args.out)
    log('final %d nets in %s' % (len(r.plan), args.out))
    return 0


if __name__ == '__main__':
    sys.exit(main())
