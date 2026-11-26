#!/usr/bin/env python3
"""Grow a legal plan net by net in HARD mode (offline, no EDA).

Accepts a net only when route_net() succeeds with every already-planned net's
copper as an obstacle, so the result stays legal by construction.  Several
orderings are tried in turn (shortest span first, then most pads, then the rest)
and each pass is checkpointed.
"""
import json, os, sys, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model6 import NL, STEP
from router6 import Router6

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/routing_batch/applied/B08-3_FC1/_after_cleanup.json'
BRIEF = ROOT + '/tools/routing_batch/deepseek_targets/B08-3_FC1_brief.json'
WORK = ROOT + '/tools/routing_batch/deepseek_b08_3'


def log(*a, **kw):
    kw.pop('flush', None)
    print(*a, flush=True, **kw)


def span(r, n):
    pads = r.net_pads(n)
    xs = [p.x for p in pads]; ys = [p.y for p in pads]
    return (max(xs)-min(xs)) + (max(ys)-min(ys))


def main():
    base_path, out_path = sys.argv[1], sys.argv[2]
    budget = float(sys.argv[3]) if len(sys.argv) > 3 else 2400.0
    dump = json.load(open(BOARD, encoding='utf-8'))
    targets = list(json.load(open(BRIEF, encoding='utf-8'))['needs_unplanned'])
    r = Router6(dump, verbose=False)
    if base_path != '-':
        for e in json.load(open(base_path, encoding='utf-8')):
            r.plan[e['net']] = {'width': e.get('width', 5.0),
                                'lines': e['lines'], 'vias': e['vias']}
        r.rebuild_new()
    log('start %d nets' % len(r.plan))
    t_end = time.time() + budget

    modes = ['span', 'pads_desc', 'pads_asc', 'span_desc']
    for mode in modes:
        todo = [n for n in targets if n not in r.plan]
        if not todo:
            break
        if mode == 'span':
            todo.sort(key=lambda n: (span(r, n), n))
        elif mode == 'span_desc':
            todo.sort(key=lambda n: (-span(r, n), n))
        elif mode == 'pads_desc':
            todo.sort(key=lambda n: (-len(r.net_pads(n)), n))
        else:
            todo.sort(key=lambda n: (len(r.net_pads(n)), n))
        log('--- mode %s: %d todo, %d planned ---' % (mode, len(todo), len(r.plan)))
        for i, net in enumerate(todo):
            if time.time() > t_end:
                log('budget reached')
                break
            t1 = time.time()
            try:
                ok, why, st = r.route_net(net, max_states=1400000, hw=1.15,
                                          via_cost=130.0, root_tries=2)
            except Exception as ex:
                r.drop_net(net)
                ok, why = False, 'exc'
            if ok:
                log('  + %-34s %5.1fs' % (net.replace('/B08_S09_FC1/', ''),
                                          time.time()-t1))
                r.dump_plan(out_path)
        log('mode %s done: %d nets' % (mode, len(r.plan)))
        if time.time() > t_end:
            break
    r.dump_plan(out_path)
    log('FINAL %d nets -> %s' % (len(r.plan), out_path))
    miss = [n for n in targets if n not in r.plan]
    log('MISSING %d: %s' % (len(miss), ','.join(n.replace('/B08_S09_FC1/','') for n in miss)))


if __name__ == '__main__':
    main()
