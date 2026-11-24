#!/usr/bin/env python3
"""Bounded offline continuation: route only nets skipped by the global cap,
using the 144-net pass1 plan as (non-protected) obstacle seed. No EDA access.
"""
import json
import os
import sys
import time

D = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(D, '..', '..', '..', '..'))
sys.path.insert(0, os.path.join(ROOT, 'tools', 'B06_batch', 'route_b062'))
import manual_router2 as m

PER_NET = float(os.environ.get('B10_CONT_PER_NET', '60'))
GLOBAL_CAP = float(os.environ.get('B10_CONT_CAP', '420'))
_orig_route_net = m.Router.route_net
_orig_heapq = m.heapq
_t0 = time.time()


class BudgetExceeded(Exception):
    pass


class HeapWatch:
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
    if time.time() - _t0 > GLOBAL_CAP:
        return False, 'global_timeout'
    _watch.deadline = time.time() + PER_NET
    _watch.n = 0
    ts = time.time()
    try:
        res = _orig_route_net(self, net, max_states, h_weight)
    except BudgetExceeded:
        m.Router.remove_net(self, net)
        res = (False, 'timeout')
    finally:
        _watch.deadline = None
    print('%s %s %.1fs' % (net, 'OK' if res[0] else 'FAIL:' + res[1],
                           time.time() - ts), flush=True)
    return res


def main():
    dump = json.load(open(os.path.join(ROOT, 'tools', 'routing_batch', 'data',
                                       'B10-1_ARGMAX.json'), encoding='utf-8'))
    plan_path = os.environ.get('B10_CONT_PLAN', os.path.join(D, 'plan.json'))
    needs_path = os.environ.get('B10_CONT_NEEDS', os.path.join(D, '_skipped_needs.json'))
    out_path = os.environ.get('B10_CONT_OUT', os.path.join(D, '_plan_continue.json'))
    plan = json.load(open(plan_path, encoding='utf-8'))
    skipped = json.load(open(needs_path, encoding='utf-8'))
    r = m.Router(dump)
    for e in plan:
        for ln in e['lines']:
            r.commit_segment(ln['X1'], ln['Y1'], ln['X2'], ln['Y2'],
                             e['net'], int(ln['Layer']))
        for v in e['vias']:
            r.commit_via(float(v[0]), float(v[1]), e['net'])
    print('seeded %d pass1 nets; continuing %d skipped nets (cap %.0fs)' %
          (len(plan), len(skipped), GLOBAL_CAP), flush=True)
    m.Router.route_net = bounded_route_net
    ok = []
    for i, net in enumerate(skipped, 1):
        if time.time() - _t0 > GLOBAL_CAP:
            print('TIME CAP reached at %d/%d' % (i, len(skipped)), flush=True)
            break
        if r.route_net(net, max_states=1500000)[0]:
            ok.append(net)
    out = list(plan)
    for net in ok:
        d = r.plan[net]
        out.append({'net': net, 'width': 10, 'lines': d['lines'],
                    'vias': d['vias'], 'failed': False})
    path = out_path
    json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('elapsed %.1fs new_ok=%d total=%d -> %s' %
          (time.time() - _t0, len(ok), len(out), path), flush=True)
    print('NEW_OK ' + ','.join(ok), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
