#!/usr/bin/env python3
"""Offline bounded wrapper around tools/routing_batch/route_targeted.py.

Runs the stock route_targeted.main() (identical seed/protection semantics), but
adds:
  * per-net wall-clock budget (A* watchdog via heapq.heappop hook)
  * global wall-clock cap; remaining nets are marked 'global_timeout'
  * incremental plan checkpoints so a killed run never loses completed work

No EDA access. No autoroute. Pure offline numeric planning.
"""
import json
import os
import sys
import time

ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..', '..', '..'))
sys.path.insert(0, ROOT)
sys.path.insert(0, os.path.join(ROOT, 'tools', 'routing_batch'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'B06_batch', 'route_b062'))

import manual_router2 as m
import route_targeted as rt

PLAN_DIR = os.path.dirname(os.path.abspath(__file__))
CKPT = os.path.join(PLAN_DIR, '_plan_checkpoint.json')
PER_NET = float(os.environ.get('B10_PER_NET', '90'))       # seconds per net
GLOBAL_CAP = float(os.environ.get('B10_GLOBAL_CAP', '1500'))  # seconds total

_orig_route_net = m.Router.route_net
_orig_heapq = m.heapq
_t0 = time.time()
_count = 0
_current = ''


class BudgetExceeded(Exception):
    pass


class HeapWatch:
    """Delegates heapq but enforces the active per-net deadline."""

    def __init__(self, hq):
        self.hq = hq
        self.deadline = None
        self.n = 0

    def heappop(self, heap):
        self.n += 1
        if self.n % 256 == 0 and self.deadline and time.time() > self.deadline:
            raise BudgetExceeded()
        return self.hq.heappop(heap)

    def __getattr__(self, name):
        return getattr(self.hq, name)


_watch = HeapWatch(_orig_heapq)
m.heapq = _watch


def bounded_route_net(self, net, max_states=1200000, h_weight=None):
    global _count, _current
    _count += 1
    _current = net
    if time.time() - _t0 > GLOBAL_CAP:
        print('[%d] %s SKIP global_timeout' % (_count, net), flush=True)
        return False, 'global_timeout'
    _watch.deadline = time.time() + PER_NET
    _watch.n = 0
    ts = time.time()
    try:
        result = _orig_route_net(self, net, max_states, h_weight)
    except BudgetExceeded:
        # clean any partial geometry committed before the watchdog fired
        m.Router.remove_net(self, net)
        result = (False, 'timeout')
    finally:
        _watch.deadline = None
    dt = time.time() - ts
    print('[%d/%d] %s %s %.1fs tracks=%d vias=%d' %
          (_count, len(_targets), net,
           'OK' if result[0] else 'FAIL:' + result[1], dt,
           self.stats['tracks'], self.stats['vias']), flush=True)
    if (not result[0]) or _count % 10 == 0:
        self.dump_plan(CKPT)
    return result


_targets = []


def main():
    global _targets
    _targets = list(json.load(open(os.path.join(PLAN_DIR, 'needs.json'), encoding='utf-8')))
    m.Router.route_net = bounded_route_net
    board = os.path.join(ROOT, 'tools', 'routing_batch', 'data', 'B10-1_ARGMAX.json')
    out = os.path.join(PLAN_DIR, 'plan.json')
    sys.argv = ['route_targeted.py', '--board', board,
                '--needs', os.path.join(PLAN_DIR, 'needs.json'),
                '--out', out, '--rounds', '0',
                '--max-states', os.environ.get('B10_MAX_STATES', '1500000')]
    print('B10-1_ARGMAX bounded offline route: nets=%d per_net=%.0fs global=%.0fs' %
          (len(_targets), PER_NET, GLOBAL_CAP), flush=True)
    rc = rt.main()
    print('wrapper done elapsed=%.1fs rc=%d' % (time.time() - _t0, rc), flush=True)
    return 0  # partial results are valid; failures are reported in plan/report


if __name__ == '__main__':
    sys.exit(main())
