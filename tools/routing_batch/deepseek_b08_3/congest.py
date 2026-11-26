#!/usr/bin/env python3
"""PathFinder negotiated-congestion planner for B08-3_FC1 (offline, no EDA).

All target nets are routed concurrently with soft obstacles:
  * hard obstacles: foreign pads, the 138 applied nets, board edge
  * soft obstacles: other planned nets' footprints (allowed at a cost)
  cost = 1 + present * bump + hist
After each iteration, conflicting nets are ripped up and re-routed with raised
'track_hist'; the historical term spreads traffic out and eventually resolves
all overlaps.  A final hard-mode check verifies that the surviving set is
conflict-free and each net re-routes legally on its own.

The last phase re-routes every surviving net in *hard* mode (other planned nets
as obstacles) so the emitted plan is legal by construction.
"""
import argparse
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model6 import NL, STEP, NEW_W, NEW_VIA_R, CLR
from router6 import Router6

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/routing_batch/applied/B08-3_FC1/_after_cleanup.json'
BRIEF = ROOT + '/tools/routing_batch/deepseek_targets/B08-3_FC1_brief.json'
WORK = ROOT + '/tools/routing_batch/deepseek_b08_3'


def log(*a, **kw):
    kw.pop('flush', None)
    print(*a, flush=True, **kw)


def _add_line(m, arr, x1, y1, x2, y2, radius, delta):
    """arr += delta over the capsule (x1,y1)-(x2,y2)."""
    r = radius + 2.0
    ix0 = max(0, int(math.floor((min(x1, x2) - r - m.xmin) / STEP)))
    ix1 = min(m.nx - 1, int(math.ceil((max(x1, x2) + r - m.xmin) / STEP)))
    iy0 = max(0, int(math.floor((min(y1, y2) - r - m.ymin) / STEP)))
    iy1 = min(m.ny - 1, int(math.ceil((max(y1, y2) + r - m.ymin) / STEP)))
    if ix1 < ix0 or iy1 < iy0:
        return
    xs = m.xmin + np.arange(ix0, ix1 + 1) * STEP
    ys = m.ymin + np.arange(iy0, iy1 + 1) * STEP
    X, Y = np.meshgrid(xs, ys)
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 <= 1e-9:
        D = np.hypot(X - x1, Y - y1)
    else:
        t = np.clip(((X - x1) * dx + (Y - y1) * dy) / l2, 0.0, 1.0)
        D = np.hypot(X - (x1 + t * dx), Y - (y1 + t * dy))
    sel = D < r
    if sel.any():
        arr[iy0:iy1 + 1, ix0:ix1 + 1][sel] += delta


def _add_disc(m, arr, x, y, radius, delta):
    r = radius + 2.0
    ix0 = max(0, int(math.floor((x - r - m.xmin) / STEP)))
    ix1 = min(m.nx - 1, int(math.ceil((x + r - m.xmin) / STEP)))
    iy0 = max(0, int(math.floor((y - r - m.ymin) / STEP)))
    iy1 = min(m.ny - 1, int(math.ceil((y + r - m.ymin) / STEP)))
    if ix1 < ix0 or iy1 < iy0:
        return
    xs = m.xmin + np.arange(ix0, ix1 + 1) * STEP
    ys = m.ymin + np.arange(iy0, iy1 + 1) * STEP
    X, Y = np.meshgrid(xs, ys)
    sel = np.hypot(X - x, Y - y) < r
    if sel.any():
        arr[iy0:iy1 + 1, ix0:ix1 + 1][sel] += delta


def add_footprint(r, present_t, present_v, p, delta):
    for ln in p['lines']:
        _add_line(r, present_t[ln['Layer']], ln['X1'], ln['Y1'], ln['X2'],
                  ln['Y2'], NEW_W + CLR, delta)
    for (x, y) in p['vias']:
        for l in range(NL):
            _add_disc(r, present_t[l], x, y, NEW_VIA_R + NEW_W / 2.0 + CLR, delta)
        _add_disc(r, present_v, x, y, NEW_VIA_R * 2 + CLR, delta)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--iters', type=int, default=10)
    ap.add_argument('--time', type=float, default=2400.0)
    ap.add_argument('--max-states', type=int, default=1200000)
    ap.add_argument('--bump', type=float, default=8.0)
    ap.add_argument('--hist-mu', type=float, default=4.0)
    ap.add_argument('--out', default=WORK + '/plan_congested.json')
    ap.add_argument('--seed-plan', default='')
    args = ap.parse_args()

    t0 = time.time()
    t_end = t0 + args.time
    dump = json.load(open(BOARD, encoding='utf-8'))
    targets = list(json.load(open(BRIEF, encoding='utf-8'))['needs_unplanned'])
    r = Router6(dump, verbose=False)

    if args.seed_plan:
        for e in json.load(open(args.seed_plan, encoding='utf-8')):
            r.plan[e['net']] = {'width': e.get('width', 5.0),
                                'lines': e['lines'], 'vias': e['vias']}
        r.rebuild_new()
        log('seeded %d nets from %s' % (len(r.plan), args.seed_plan))

    order = sorted(targets, key=lambda n: (-len(r.net_pads(n)), n))
    present_t = np.zeros((NL, r.ny, r.nx), np.int16)
    present_v = np.zeros((r.ny, r.nx), np.int16)
    hist_t = np.zeros((NL, r.ny, r.nx), np.float32)

    # occupancy for existing seed nets
    for net in list(r.plan):
        add_footprint(r, present_t, present_v, r.plan[net], 1)

    best_n = -1
    best = None
    for it in range(args.iters):
        if time.time() > t_end:
            log('time budget')
            break
        todo = [n for n in order if n not in r.plan]
        log('\n--- iter %d: %d todo, %d planned, %d conflicts ---' %
            (it, len(todo), len(r.plan), int((present_t > 1).sum())), flush=True)
        for net in todo:
            if time.time() > t_end:
                break
            soft = (present_t.astype(np.float32) * args.bump) + hist_t * args.hist_mu
            t1 = time.time()
            try:
                ok, why, st = r.route_net_soft(net, soft=soft,
                                               max_states=args.max_states,
                                               hw=1.1, via_cost=120.0,
                                               root_tries=2, soft_mode=True)
            except Exception as ex:
                r.drop_net(net)
                ok, why = False, 'exc:%s' % ex
            if ok:
                add_footprint(r, present_t, present_v, r.plan[net], 1)
                log('  + %-34s %5.1fs' % (net.replace('/B08_S09_FC1/', ''),
                                          time.time() - t1))
            else:
                log('  . %-34s %-12s %5.1fs' % (net.replace('/B08_S09_FC1/', ''),
                                                why, time.time() - t1))
        conf = int((present_t > 1).sum())
        confv = int((present_v > 1).sum())
        log('iter %d done: planned=%d conflicts track=%d via=%d' %
            (it, len(r.plan), conf, confv), flush=True)
        if len(r.plan) > best_n:
            best_n = len(r.plan)
            best = json.loads(json.dumps(r.plan))
        if conf == 0 and confv == 0:
            log('congestion resolved')
            break
        # rip up conflicted nets
        hot = set()
        for l in range(NL):
            ys, xs = np.nonzero(present_t[l] > 1)
            for y, x in zip(ys, xs):
                oid = int(r.new_owner_track[l, y, x])
                if oid > 0:
                    hot.add(oid)
        mor = {v: k for k, v in r.net_id.items()}
        hot_names = [mor[o] for o in hot if o in mor and mor[o] in r.plan]
        for net in hot_names:
            add_footprint(r, present_t, present_v, r.plan[net], -1)
            r.drop_net(net)
        hist_t += (present_t > 1).astype(np.float32) * 8.0
        log('  rip-up %d conflicted nets; hist max %.0f' %
            (len(hot_names), float(hist_t.max())))

    if best is not None:
        r.plan = json.loads(json.dumps(best))
        r.rebuild_new()
    log('\nbest concurrent plan: %d nets' % len(r.plan))

    # ---- hard-mode revalidation: greedy re-route with retry passes ----
    log('hard-mode revalidation ...')
    keep = {}
    cand = list(r.plan)
    # start with the nets that already had fewest conflicts (shortest first)
    cand.sort(key=lambda n: (len(r.plan[n]['lines']) + len(r.plan[n]['vias']), n))
    for rnd in range(4):
        todo = [n for n in cand if n not in keep]
        if not todo:
            break
        gained = 0
        failed = []
        for net in todo:
            r.plan = json.loads(json.dumps(keep))
            r.rebuild_new()
            r.invalidate()
            try:
                ok, why, st = r.route_net(net, max_states=2200000, hw=1.15,
                                          via_cost=130.0, root_tries=3)
            except Exception:
                r.drop_net(net)
                ok = False
            if ok:
                keep[net] = json.loads(json.dumps(r.plan[net]))
                gained += 1
            else:
                failed.append(net)
        log('  revalidate pass %d: +%d -> %d nets (%d failed)' %
            (rnd, gained, len(keep), len(failed)))
        cand = failed + [n for n in cand if n in keep]
        if not gained:
            break
    r.plan = json.loads(json.dumps(keep))
    r.rebuild_new()
    log('revalidated %d nets' % len(r.plan))
    r.dump_plan(args.out)
    miss = [n for n in targets if n not in r.plan]
    log('plan -> %s' % args.out)
    log('MISSING %d: %s' % (len(miss),
                            ','.join(n.replace('/B08_S09_FC1/', '') for n in miss)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
