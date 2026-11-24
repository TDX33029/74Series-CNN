#!/usr/bin/env python3
"""Offline focused retry: seed the current 230-net plan as (non-protected)
obstacles, rip up local blockers, retry the 20 failed nets, restore any
irreparably ripped net from its original geometry. No EDA access.
"""
import json
import sys
import time

sys.path.insert(0, 'tools/B06_batch/route_b062')
import manual_router2 as m
from route_driver import box_counts

BOARD = 'tools/routing_batch/data/B09-1_FC2.json'
PLAN = 'tools/routing_batch/plans/B09-1_FC2/plan.json'
FAILED = 'tools/routing_batch/plans/B09-1_FC2/_failed_needs.json'
OUT = 'tools/routing_batch/plans/B09-1_FC2/_plan_retry.json'
LIMIT = 780.0  # 13 minute wall-clock cap


def restore(r, orig, net):
    e = orig[net]
    d = r.plan.setdefault(net, {'lines': [], 'vias': []})
    for ln in e['lines']:
        d['lines'].append({'Layer': ln['Layer'], 'X1': ln['X1'], 'Y1': ln['Y1'],
                           'X2': ln['X2'], 'Y2': ln['Y2']})
        r.commit_segment(ln['X1'], ln['Y1'], ln['X2'], ln['Y2'], net, int(ln['Layer']))
    for v in e['vias']:
        d['vias'].append([float(v[0]), float(v[1])])
        r.commit_via(float(v[0]), float(v[1]), net)


def main():
    dump = json.load(open(BOARD, encoding='utf-8'))
    plan = json.load(open(PLAN, encoding='utf-8'))
    failed = json.load(open(FAILED, encoding='utf-8'))
    orig = {e['net']: e for e in plan}

    r = m.Router(dump)
    for e in plan:                      # seed existing copper as obstacles
        for ln in e['lines']:
            r.commit_segment(ln['X1'], ln['Y1'], ln['X2'], ln['Y2'],
                             e['net'], int(ln['Layer']))
        for v in e['vias']:
            r.commit_via(float(v[0]), float(v[1]), e['net'])
    print('seeded %d plan nets' % len(plan), flush=True)

    t0 = time.time()
    new_ok, still = [], []
    for net in failed:
        if time.time() - t0 > LIMIT:
            print('TIME CAP reached', flush=True)
            break
        cnt = box_counts(r, net)
        cand = [x for x, _ in cnt.most_common() if x in orig and x != net]
        ripped = []
        for b in cand[:4]:
            r.remove_net(b)
            ripped.append(b)
        ts = time.time()
        ok, why = r.route_net(net, max_states=1500000)
        print('[%s] %s %.1fs ripped=%s' %
              (net, 'OK' if ok else 'FAIL:' + why, time.time() - ts,
               ','.join(ripped)), flush=True)
        rollback = False
        for b in ripped:
            ok2, _ = r.route_net(b, max_states=1500000)
            if not ok2:
                rollback = True
                print('  rollback: cannot reroute %s' % b, flush=True)
                break
        if rollback:
            if ok:
                r.remove_net(net)
            for b in ripped:
                if b in r.plan:
                    r.remove_net(b)
                restore(r, orig, b)
            ok, why = False, 'rip_restore'
        if ok:
            new_ok.append(net)
        else:
            still.append(net)

    still += [n for n in failed if n not in new_ok and n not in still]
    still = list(dict.fromkeys(still))

    out = []
    for net, e in orig.items():
        if net in r.plan:
            d = r.plan[net]
            out.append({'net': net, 'width': 10, 'lines': d['lines'],
                        'vias': d['vias'], 'failed': False})
        else:
            out.append(e)
    for net in new_ok:
        d = r.plan[net]
        out.append({'net': net, 'width': 10, 'lines': d['lines'],
                    'vias': d['vias'], 'failed': False})

    json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('elapsed %.1fs new_ok=%d still=%d out=%d' %
          (time.time() - t0, len(new_ok), len(still), len(out)), flush=True)
    print('NEW_OK ' + ','.join(new_ok), flush=True)
    print('STILL ' + ','.join(still), flush=True)
    return 0


if __name__ == '__main__':
    sys.exit(main())
