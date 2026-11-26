#!/usr/bin/env python3
"""Merge candidate plans and repair conflicts (offline, no EDA).

1. load every run_*.json produced by runner.py
2. start from the largest clean plan
3. greedily add still-missing nets (routing against the current plan)
4. for nets that fail, rip up up to --k crowding nets, retry, then restore
5. audit the merged plan (connectivity + clearance) and write the final file
"""
import argparse
import glob
import itertools
import json
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model6 import NL, STEP
from router6 import Router6
import audit_plan

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/routing_batch/applied/B08-3_FC1/_after_cleanup.json'
BRIEF = ROOT + '/tools/routing_batch/deepseek_targets/B08-3_FC1_brief.json'
WORK = ROOT + '/tools/routing_batch/deepseek_b08_3'


def log(*a):
    print(*a, flush=True)


def load_candidates():
    out = []
    for f in sorted(glob.glob(WORK + '/run_*.json')):
        try:
            arr = json.load(open(f, encoding='utf-8'))
        except Exception:
            continue
        if not arr:
            continue
        plan = {e['net']: {'width': e.get('width', 5.0),
                           'lines': e['lines'], 'vias': e['vias']}
                for e in arr if not e.get('failed')}
        out.append((len(plan), os.path.basename(f), plan))
    out.sort(reverse=True, key=lambda t: t[0])
    return out


def set_plan(r, plan):
    r.plan = json.loads(json.dumps(plan))
    r.rebuild_new()
    r.invalidate()


def audit(r, dump):
    r.dump_plan(WORK + '/_merge_tmp.json')
    arr = json.load(open(WORK + '/_merge_tmp.json', encoding='utf-8'))
    return audit_plan.audit(dump, arr)


def clean(r, dump, label=''):
    a = audit(r, dump)
    ok = (not a['connectivity_fail'] and not a['pad_touch_fail']
          and not a['clearance'])
    if not ok and label:
        log('   [%s] unclean: conn=%d pad=%d clr=%d' %
            (label, len(a['connectivity_fail']), len(a['pad_touch_fail']),
             len(a['clearance'])))
    return ok, a


def crowding(r, net, new_only=True):
    pads = r.net_pads(net)
    x0 = min(p.x for p in pads) - 260
    x1 = max(p.x for p in pads) + 260
    y0 = min(p.y for p in pads) - 260
    y1 = max(p.y for p in pads) + 260
    ix0 = max(0, int((x0 - r.xmin) // STEP))
    ix1 = min(r.nx - 1, int((x1 - r.xmin) // STEP))
    iy0 = max(0, int((y0 - r.ymin) // STEP))
    iy1 = min(r.ny - 1, int((y1 - r.ymin) // STEP))
    ids = {}
    for l in range(NL):
        for arr in (r.new_owner_track[l], r.new_owner_via[l]):
            sub = arr[iy0:iy1 + 1, ix0:ix1 + 1]
            vals, cnt = np.unique(sub[sub > 0], return_counts=True)
            for v, c in zip(vals, cnt):
                ids[int(v)] = ids.get(int(v), 0) + int(c)
    name = {v: k for k, v in r.net_id.items()}
    out = []
    for oid, c in ids.items():
        n = name.get(oid)
        if not n or n == net:
            continue
        if new_only and n not in r.plan:
            continue
        out.append((c, n))
    out.sort()
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--k', type=int, default=4)
    ap.add_argument('--time', type=float, default=1800.0)
    ap.add_argument('--max-states', type=int, default=2500000)
    ap.add_argument('--out', default=WORK + '/plan_merged.json')
    args = ap.parse_args()
    t0 = time.time()
    t_end = t0 + args.time

    dump = json.load(open(BOARD, encoding='utf-8'))
    targets = list(json.load(open(BRIEF, encoding='utf-8'))['needs_unplanned'])
    cands = load_candidates()
    log('candidates:')
    for n, f, _ in cands:
        log('   %2d nets  %s' % (n, f))

    r = Router6(dump, verbose=False)
    best = None
    for n, f, plan in cands:
        set_plan(r, plan)
        ok, _ = clean(r, dump, f)
        if ok:
            best = (n, f, plan)
            log('base = %s (%d nets, audited clean)' % (f, n))
            break
        log('   base candidate %s rejected' % f)
    if best is None:
        log('no clean base candidate')
        return 1
    set_plan(r, best[2])

    union = set()
    for _, _, p in cands:
        union |= set(p)
    log('\nunion across candidates: %d/%d' % (len(union), len(targets)))

    # ---- greedy add from other candidates (no rip-up) ----
    added = []
    for _, f, plan in cands:
        for net in list(plan):
            if net in r.plan:
                continue
            try:
                ok, why, st = r.route_net(net, max_states=args.max_states,
                                          hw=1.15, via_cost=130.0, root_tries=3)
            except Exception:
                r.drop_net(net)
                ok, why = False, 'exc'
            if ok:
                added.append(net)
                log('  + %-34s from %s' % (net.replace('/B08_S09_FC1/', ''), f))
            elif r.plan.get(net):
                r.drop_net(net)
    log('greedy add: %d  -> %d nets' % (len(added), len(r.plan)))
    ok, _ = clean(r, dump, 'after greedy')
    if not ok:
        log('reverting greedy adds')
        set_plan(r, best[2])
        added = []

    # ---- rip-up repair for the rest ----
    for rnd in range(3):
        missing = [n for n in targets if n not in r.plan]
        if not missing:
            break
        log('\n=== repair round %d: %d missing ===' % (rnd, len(missing)))
        progress = False
        for net in missing:
            if time.time() > t_end:
                log('time budget reached')
                break
            cands2 = [n for _, n in crowding(r, net)][:10]
            snap = json.loads(json.dumps(r.plan))
            ok = False
            for k in range(0, min(args.k, len(cands2)) + 1):
                for combo in itertools.combinations(cands2, k):
                    if time.time() > t_end:
                        break
                    set_plan(r, snap)
                    for n in combo:
                        r.drop_net(n)
                    try:
                        got, why, st = r.route_net(net, max_states=args.max_states,
                                                   hw=1.15, via_cost=130.0,
                                                   root_tries=2)
                    except Exception:
                        r.drop_net(net)
                        got, why = False, 'exc'
                    if not got:
                        continue
                    restored = 0
                    for n in combo:
                        if r.route_net(n, max_states=args.max_states, hw=1.15,
                                       via_cost=130.0, root_tries=1)[0]:
                            restored += 1
                    okc, _ = clean(r, dump)
                    if okc and len(r.plan) > best[0] + len(added):
                        log('  %-32s OK (rip %s, restored %d/%d) nets=%d' %
                            (net.replace('/B08_S09_FC1/', ''),
                             ','.join(c.replace('/B08_S09_FC1/', '') for c in combo) or '-',
                             restored, len(combo), len(r.plan)))
                        snap = json.loads(json.dumps(r.plan))
                        ok = True
                        progress = True
                        break
                    set_plan(r, snap)
                if ok:
                    break
            if not ok:
                set_plan(r, snap)
        if not progress:
            log('no progress in repair round')
            break

    ok, a = clean(r, dump, 'final')
    log('\nfinal: %d nets, clean=%s' % (len(r.plan), ok))
    log(json.dumps(a['summary'], indent=1))
    r.dump_plan(args.out)
    log('plan -> %s' % args.out)
    missing = [n for n in targets if n not in r.plan]
    log('MISSING %d: %s' % (len(missing),
                            ','.join(n.replace('/B08_S09_FC1/', '') for n in missing)))
    return 0


if __name__ == '__main__':
    sys.exit(main())
