#!/usr/bin/env python3
"""PathFinder-style negotiated-congestion planner for B08-3_FC1 (offline).

All 78 never-planned nets are routed concurrently.  Every successful net puts
its footprint into an *occupancy* grid; congestion cost = present * hist where
present counts concurrent users and hist grows each iteration for conflicts.
The 138 already-applied nets stay frozen hard obstacles (never ripped up).

Iteration structure
  1. route every net with current penalties (difficulty order),
  2. measure conflicts (overlap of two nets' footprints on the same layer),
  3. add hist*mu to conflicting cells, raise present cost,
  4. rip up and re-route conflicting + failing nets,
  5. stop at zero conflicts or iteration/time cap.

Everything is geometry on the dump. No EDA access.
"""
import json
import math
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model6 import Model, NL, STEP, NEW_W, NEW_VIA_R, CLR
from router6 import Router6

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/routing_batch/applied/B08-3_FC1/_after_cleanup.json'
BRIEF = ROOT + '/tools/routing_batch/deepseek_targets/B08-3_FC1_brief.json'
WORK = ROOT + '/tools/routing_batch/deepseek_b08_3'


class Congestion:
    """Per-cell concurrency bookkeeping for 5 mil tracks and 24 mil vias."""

    def __init__(self, nx, ny):
        self.nx, self.ny = nx, ny
        self.track_present = np.zeros((NL, ny, nx), np.int16)
        self.track_hist = np.zeros((NL, ny, nx), np.float32)
        self.via_present = np.zeros((ny, nx), np.int16)
        self.via_hist = np.zeros((ny, nx), np.float32)


def stamp(m, arr, x1, y1, x2, y2, radius, delta):
    """Add delta to arr over the same footprint model6 uses for clearance."""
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
        sub = arr[iy0:iy1 + 1, ix0:ix1 + 1]
        sub[sel] += delta


def stamp_disc(m, arr, x, y, radius, delta):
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
        sub = arr[iy0:iy1 + 1, ix0:ix1 + 1]
        sub[sel] += delta


def add_footprint(m, cong, p, sign):
    for ln in p['lines']:
        stamp(m, cong.track_present[ln['Layer']], ln['X1'], ln['Y1'],
              ln['X2'], ln['Y2'], NEW_W + CLR, sign)
    for (x, y) in p['vias']:
        for l in range(NL):
            stamp_disc(m, cong.track_present[l], x, y,
                       NEW_VIA_R + NEW_W / 2.0 + CLR, sign)
        stamp_disc(m, cong.via_present, x, y, NEW_VIA_R * 2 + CLR, sign)


def main():
    dump = json.load(open(BOARD, encoding='utf-8'))
    targets = list(json.load(open(BRIEF, encoding='utf-8'))['needs_unplanned'])
    r = Router6(dump)
    cong = Congestion(r.nx, r.ny)

    # difficulty: fewest hub cells / shortest pockets first is approximated by
    # pad count desc then net name; most constrained = multi-pad big nets.
    order = sorted(targets, key=lambda n: (-len(r.net_pads(n)), n))
    print('order head:', [n.replace('/B08_S09_FC1/', '') for n in order[:6]], flush=True)

    planned = {}          # net -> plan entry (same object as r.plan[net])
    present_bump = 0.0
    mu = 6.0
    max_rounds = 12
    t_start = time.time()
    time_budget = float(os.environ.get('CONG_TIME', '3600'))

    for rnd in range(max_rounds):
        todo = [n for n in order if n not in r.plan]
        print('\n--- round %d: %d nets to route, %d planned, %.0fs elapsed ---'
              % (rnd, len(todo), len(r.plan), time.time() - t_start), flush=True)
        if not todo:
            break
        for net in todo:
            if time.time() - t_start > time_budget:
                print('time budget reached', flush=True)
                break
            soft = ((cong.track_present.astype(np.float32) * (present_bump + mu))
                    + cong.track_hist * mu)
            t0 = time.time()
            ok, why, st = r.route_net_soft(net, soft=soft, max_states=3000000,
                                           hw=1.15, via_cost=140.0)
            if ok:
                add_footprint(r, cong, r.plan[net], +1)
                planned[net] = True
                print('  %-36s OK   %6.1fs' % (net.replace('/B08_S09_FC1/', ''),
                                               time.time() - t0), flush=True)
            else:
                print('  %-36s FAIL %-12s %6.1fs' %
                      (net.replace('/B08_S09_FC1/', ''), why, time.time() - t0),
                      flush=True)
        # conflict analysis
        tr = cong.track_present
        conf_track = int((tr > 1).sum())
        conf_via = int((cong.via_present > 1).sum())
        print('conflicts: track cells=%d via cells=%d' % (conf_track, conf_via), flush=True)
        if conf_track == 0 and conf_via == 0:
            break
        # rip up nets involved in conflicts
        hot = set()
        for l in range(NL):
            ys, xs = np.nonzero(tr[l] > 1)
            for y, x in zip(ys, xs):
                oid = r.new_owner_track[l, y, x]
                if oid:
                    hot.add(oid)
        for net in list(r.plan):
            oid = r.net_id.get(net)
            if oid in hot:
                add_footprint(r, cong, r.plan[net], -1)
                r.drop_net(net)
        # historical cost grows where conflicts happened
        cong.track_hist += (tr > 1).astype(np.float32) * 10.0
        cong.via_hist += (cong.via_present > 1).astype(np.float32) * 10.0
        present_bump += 4.0
        print('rip-up: %d nets remain planned' % len(r.plan), flush=True)

    ok_nets = sorted(r.plan)
    print('\nfinal planned %d / %d' % (len(ok_nets), len(targets)), flush=True)
    print('FAILED: %s' % ','.join(n for n in targets if n not in r.plan), flush=True)
    path = WORK + '/plan_draft.json'
    r.dump_plan(path)
    print('plan ->', path)
    return 0


if __name__ == '__main__':
    sys.exit(main())
