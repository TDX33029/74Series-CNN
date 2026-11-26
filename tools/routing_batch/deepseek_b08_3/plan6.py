#!/usr/bin/env python3
"""Robust offline planner for B08-3_FC1 residual nets (no EDA access).

Strategy
  pass 1   route all 78 nets sequentially in a difficulty order
           (fewest usable pad-hub cells first = most constrained first)
  pass 2+  for each still-failed net: look at the newly planned nets whose
           copper crowds it, rip up the cheapest few, retry, then re-route the
           ripped nets.  Keep the best (most nets routed) state.
  pass N   exhaustive local rip-up: try every combination of up to 3 crowding
           nets for each remaining failure.

The 138 applied nets are permanent obstacles (never touched).  Every guard is
exception-safe: a failing net is recorded and skipped, never aborting the run.
"""
import itertools
import json
import os
import sys
import time
import traceback

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from model6 import NL, STEP
from router6 import Router6

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/routing_batch/applied/B08-3_FC1/_after_cleanup.json'
BRIEF = ROOT + '/tools/routing_batch/deepseek_targets/B08-3_FC1_brief.json'
WORK = ROOT + '/tools/routing_batch/deepseek_b08_3'
TIME_BUDGET = float(os.environ.get('PLAN_TIME', '4200'))


def log(*a):
    print(*a, flush=True)


class Planner:
    def __init__(self, dump, targets):
        self.dump = dump
        self.targets = targets
        self.r = Router6(dump)
        self.results = {}       # net -> (ok, why, states)
        self.best = None
        self.best_n = -1

    # ---------- helpers ----------
    def hubs_ok(self, net):
        r = self.r
        for p in r.net_pads(net):
            if not r.pad_hub(net, p):
                return False
        return True

    def order(self):
        r = self.r
        def key(net):
            pads = r.net_pads(net)
            h = 0
            for p in pads:
                h += len(r.pad_hub(net, p))
            return (h, -len(pads), net)
        return sorted(self.targets, key=key)

    def try_net(self, net, max_states=1500000, root_tries=3):
        t0 = time.time()
        try:
            ok, why, st = self.r.route_net(net, max_states=max_states, hw=1.15,
                                           via_cost=130.0, root_tries=root_tries)
        except Exception as e:  # never abort the batch
            traceback.print_exc()
            self.r.drop_net(net)
            return False, 'error:%s' % type(e).__name__, 0, time.time() - t0
        self.results[net] = (ok, why)
        return ok, why, st, time.time() - t0

    def crowding(self, net, new_only=True):
        """Newly planned nets whose copper footprint is near this net's pads."""
        r = self.r
        pads = r.net_pads(net)
        x0 = min(p.x for p in pads) - 200
        x1 = max(p.x for p in pads) + 200
        y0 = min(p.y for p in pads) - 200
        y1 = max(p.y for p in pads) + 200
        ix0 = max(0, int((x0 - r.xmin) // STEP))
        ix1 = min(r.nx - 1, int((x1 - r.xmin) // STEP))
        iy0 = max(0, int((y0 - r.ymin) // STEP))
        iy1 = min(r.ny - 1, int((y1 - r.ymin) // STEP))
        ids = {}
        for l in range(NL):
            sub = r.new_owner_track[l, iy0:iy1 + 1, ix0:ix1 + 1]
            vals, cnt = np.unique(sub[sub > 0], return_counts=True)
            for v, c in zip(vals, cnt):
                ids[int(v)] = ids.get(int(v), 0) + int(c)
            sub = r.new_owner_via[l, iy0:iy1 + 1, ix0:ix1 + 1]
            vals, cnt = np.unique(sub[sub > 0], return_counts=True)
            for v, c in zip(vals, cnt):
                ids[int(v)] = ids.get(int(v), 0) + int(c)
        name = {v: k for k, v in r.net_id.items()}
        out = []
        for oid, c in ids.items():
            n = name.get(oid)
            if not n or n == net:
                continue
            if new_only and n not in self.r.plan:
                continue
            out.append((c, n))
        out.sort()
        return out

    def snapshot(self):
        return {n: json.loads(json.dumps(p)) for n, p in self.r.plan.items()}

    def audit(self):
        import audit_plan
        self.r.dump_plan(WORK + '/_tmp_audit.json')
        plan = json.load(open(WORK + '/_tmp_audit.json', encoding='utf-8'))
        return audit_plan.audit(self.dump, plan)

    def restore(self, snap):
        self.r.plan = json.loads(json.dumps(snap))
        self.r.rebuild_new()
        self.r.invalidate()

    def footprint_len(self):
        tot = 0.0
        for p in self.r.plan.values():
            for ln in p['lines']:
                tot += abs(ln['X2'] - ln['X1']) + abs(ln['Y2'] - ln['Y1'])
            tot += len(p['vias']) * 20.0
        return tot

    def save_best(self):
        n = len(self.r.plan)
        res = self.audit()
        if (res['connectivity_fail'] or res['pad_touch_fail']
                or res['clearance']):
            log('   [reject] plan not clean: conn=%d pad=%d clr=%d' %
                (len(res['connectivity_fail']), len(res['pad_touch_fail']),
                 len(res['clearance'])))
            return False
        if n > self.best_n:
            self.best_n = n
            self.best = self.snapshot()
            log('   [best] %d nets, cost %.0f' % (n, self.footprint_len()))
            return True
        return False

    # ---------- passes ----------
    def pass1(self, t_end):
        log('\n=== pass 1: sequential ===')
        for i, net in enumerate(self.order()):
            if time.time() > t_end:
                log('time budget hit in pass 1')
                break
            ok, why, st, dt = self.try_net(net)
            log('[%2d/%2d] %-36s %-4s %-12s st=%8d %5.1fs' %
                (i + 1, len(self.targets), net.replace('/B08_S09_FC1/', ''),
                 'OK' if ok else 'FAIL', why, st, dt))
        self.save_best()

    def pass_ripk(self, t_end, k=3, rounds=4):
        r = self.r
        for rnd in range(rounds):
            failed = [n for n in self.targets if n not in r.plan]
            if not failed:
                return
            log('\n=== rip-up k<=%d round %d: %d failed ===' % (k, rnd, len(failed)))
            improved = False
            for net in failed:
                if time.time() > t_end:
                    log('time budget hit in rip-up')
                    return
                cands = self.crowding(net)
                if not cands:
                    continue
                names = [n for _, n in cands[:k]]
                snap = self.snapshot()
                for n in names:
                    r.drop_net(n)
                ok, why, st, dt = self.try_net(net)
                if ok:
                    # re-route the nets we ripped up (they are usually easy)
                    restored = 0
                    for n in names:
                        ok2, why2, st2, dt2 = self.try_net(n, max_states=1200000,
                                                           root_tries=2)
                        if ok2:
                            restored += 1
                        log('     re-route %-32s %-4s %-10s %5.1fs' %
                            (n.replace('/B08_S09_FC1/', ''), 'OK' if ok2 else 'FAIL',
                             why2, dt2))
                    log('  %-36s OK after ripping %d (restored %d/%d) %5.1fs' %
                        (net.replace('/B08_S09_FC1/', ''), len(names), restored,
                         len(names), dt))
                    if len(r.plan) >= self.best_n:
                        improved = improved or self.save_best()
                else:
                    self.restore(snap)
            if not improved:
                log('   no improvement this round')
                break

    def pass_combo(self, t_end):
        """Exhaustive 1..3-net rip-up for each remaining failure."""
        r = self.r
        failed = [n for n in self.targets if n not in r.plan]
        if not failed:
            return
        log('\n=== combo rip-up: %d failed ===' % len(failed))
        for net in failed:
            if time.time() > t_end:
                log('time budget hit in combo')
                return
            cands = [n for _, n in self.crowding(net)][:8]
            if not cands:
                log('  %-36s no crowding nets' % net.replace('/B08_S09_FC1/', ''))
                continue
            best_local = None
            for k in (1, 2, 3):
                if len(cands) < k:
                    break
                improved = False
                for combo in itertools.combinations(cands, k):
                    if time.time() > t_end:
                        break
                    snap = self.snapshot()
                    for n in combo:
                        r.drop_net(n)
                    ok, why, st, dt = self.try_net(net, max_states=1500000,
                                                   root_tries=2)
                    if ok:
                        restored = 0
                        for n in combo:
                            if self.try_net(n, max_states=1000000,
                                            root_tries=1)[0]:
                                restored += 1
                        log('  %-34s OK rip %s restored %d/%d' %
                            (net.replace('/B08_S09_FC1/', ''),
                             ','.join(c.replace('/B08_S09_FC1/', '') for c in combo),
                             restored, len(combo)))
                        if len(r.plan) > self.best_n:
                            self.save_best()
                        improved = True
                        break
                    self.restore(snap)
                if improved:
                    break
                if time.time() > t_end:
                    break
            if net not in r.plan:
                log('  %-34s still failed' % net.replace('/B08_S09_FC1/', ''))

    def finalize(self):
        r = self.r
        if self.best is not None and self.best_n > len(r.plan):
            log('restoring best state (%d nets) over current (%d nets)' %
                (self.best_n, len(r.plan)))
            self.restore(self.best)
        path = WORK + '/plan_draft.json'
        r.dump_plan(path)
        log('\nplan -> %s  nets=%d' % (path, len(r.plan)))
        failed = [n for n in self.targets if n not in r.plan]
        log('FAILED %d: %s' % (len(failed), ','.join(failed)))
        json.dump({'planned': sorted(r.plan), 'failed': failed,
                   'results': {k: list(v) for k, v in self.results.items()}},
                  open(WORK + '/plan6_results.json', 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        return len(failed)


def main():
    t0 = time.time()
    t_end = t0 + TIME_BUDGET
    dump = json.load(open(BOARD, encoding='utf-8'))
    targets = list(json.load(open(BRIEF, encoding='utf-8'))['needs_unplanned'])
    log('targets %d budget %.0fs' % (len(targets), TIME_BUDGET))
    p = Planner(dump, targets)
    p.pass1(t_end)
    p.pass_ripk(t_end, k=3, rounds=3)
    p.pass_combo(t_end)
    p.finalize()
    log('total %.1fs' % (time.time() - t0))
    return 0


if __name__ == '__main__':
    sys.exit(main())
