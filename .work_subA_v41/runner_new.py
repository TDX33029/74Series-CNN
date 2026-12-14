#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Route ALL 312 signal nets on the re-ordered layout (empty board, no v28 seed)."""
import json, time, sys, math, os, subprocess, argparse
sys.path.insert(0, '.work_subA_v41')
import astar
from runner import prim  # reuse

ROOT = os.path.abspath('.')
SBOX = os.path.join(ROOT, '.work_subA_v41', 'newroot')

def validate2(path):
    ap = os.path.abspath(path)
    r1 = subprocess.run([sys.executable, os.path.join(ROOT, '.work_conn_20261213/plan/check21.py'), ap],
                        capture_output=True, text=True, cwd=SBOX)
    r2 = subprocess.run([sys.executable, os.path.join(ROOT, '.work_conn_20261213/plan/angle_check.py'), ap],
                        capture_output=True, text=True, cwd=SBOX)
    return r1.stdout + r1.stderr, r2.stdout + r2.stderr

LAYOUT = '.work_conn_20261213/plan/subA_pads_layout.json'
PLAN_OUT = '.work_conn_20261213/plan/subA_v41_plan.json'
STATE = '.work_subA_v41/state_new.json'
POWER = {'GND', '+5V', '+VLED'}

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--via', type=float, default=90.0)
    ap.add_argument('--time', type=float, default=4 * 3600)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--batch', type=int, default=25)
    ap.add_argument('--order', default='desc', choices=['desc', 'asc', 'name'])
    ap.add_argument('--maxexp', type=int, default=3000000)
    args = ap.parse_args()

    t00 = time.time()
    pads = astar.load_pads(LAYOUT)
    M = astar.Maps(pads, segs=[], vias=[])
    S = json.load(open('.work_conn_20261213/plan/signal_nets_new.json', encoding='utf-8'))
    nets = [n for n in S if n not in POWER and len(S[n]) >= 2]
    bynet = {}
    for p in pads:
        if p['net']:
            bynet.setdefault(p['net'], []).append(p)
    missing = [n for n in nets if n not in bynet]
    assert not missing, missing[:3]
    def span(n):
        ps = bynet[n]
        return max(p['x'] for p in ps) - min(p['x'] for p in ps)
    if args.order == 'desc':
        nets.sort(key=span, reverse=True)
    elif args.order == 'asc':
        nets.sort(key=span)
    print('routing %d nets on NEW layout, order=%s, via=%.0f' % (len(nets), args.order, args.via), flush=True)

    state = {}
    if os.path.exists(STATE):
        state = json.load(open(STATE, encoding='utf-8'))
        for n, st in state.items():
            if st['status'] == 'ok':
                M.commit(st['lines'], st['vias'])
        print('resume: %d nets in state' % len(state), flush=True)

    fails = []
    done = 0
    t_start = time.time()
    for n in nets:
        if n in state:
            continue
        if args.limit and done >= args.limit:
            break
        if time.time() - t_start > args.time:
            print('time budget reached', flush=True)
            break
        ps = bynet[n]
        tb, vb = M.for_net(ps)
        res = None
        used = None
        t1 = time.time()
        for vc in (args.via, 40.0, 160.0):
            r = prim(tb, vb, ps, vc, args.maxexp)
            if r:
                res = r
                used = vc
                break
        dt = time.time() - t1
        if res:
            lines, vias = res
            state[n] = dict(status='ok', lines=lines, vias=vias, vc=used, t=round(dt, 2))
            M.commit(lines, vias)
            print('[%3d/%d] OK   %-40s pads=%2d seg=%3d via=%2d %.1fs' %
                  (len([1 for k in state.values() if k['status'] == 'ok']), len(nets), n, len(ps), len(lines), len(vias), dt), flush=True)
        else:
            state[n] = dict(status='fail', lines=[], vias=[], t=round(dt, 2))
            fails.append(n)
            print('[---/%d] FAIL %-40s pads=%2d %.1fs' % (len(nets), n, len(ps), dt), flush=True)
        done += 1
        json.dump(state, open(STATE, 'w'), ensure_ascii=False)
        if done % args.batch == 0:
            nok = len([1 for k in state.values() if k['status'] == 'ok'])
            print('--- progress: ok=%d fail=%d elapsed %.0fs ---' % (nok, len(fails), time.time() - t_start), flush=True)
            # write current best legal plan (failed nets marked, so always legal)
            plan = [dict(net=n2, width=6,
                         lines=state[n2]['lines'] if n2 in state and state[n2]['status'] == 'ok' else [],
                         vias=state[n2]['vias'] if n2 in state and state[n2]['status'] == 'ok' else [],
                         failed=not (n2 in state and state[n2]['status'] == 'ok')) for n2 in nets]
            plan += [dict(net=p, width=6, lines=[], vias=[], failed=True) for p in ('GND', '+5V', '+VLED')]
            json.dump(plan, open('.work_subA_v41/_cand_new.json', 'w'), ensure_ascii=False)
            c21, ang = validate2('.work_subA_v41/_cand_new.json')
            legal = ('total: 0' in c21) and ('non-HV45: 0' in ang) and ('90deg joints: 0' in ang)
            print('--- batch legal=%s ok=%d ---' % (legal, nok), flush=True)
            if not legal:
                print(c21[-1500:], ang[-300:])
    # final
    nok = len([1 for k in state.values() if k['status'] == 'ok'])
    plan = [dict(net=n2, width=6,
                 lines=state[n2]['lines'] if n2 in state and state[n2]['status'] == 'ok' else [],
                 vias=state[n2]['vias'] if n2 in state and state[n2]['status'] == 'ok' else [],
                 failed=not (n2 in state and state[n2]['status'] == 'ok')) for n2 in nets]
    plan += [dict(net=p, width=6, lines=[], vias=[], failed=True) for p in ('GND', '+5V', '+VLED')]
    json.dump(plan, open('.work_subA_v41/_cand_new.json', 'w'), ensure_ascii=False)
    c21, ang = validate2('.work_subA_v41/_cand_new.json')
    legal = ('total: 0' in c21) and ('non-HV45: 0' in ang) and ('90deg joints: 0' in ang)
    print('FINAL ok=%d/%d legal=%s elapsed %.0fs' % (nok, len(nets), legal, time.time() - t_start), flush=True)
    if legal:
        json.dump(plan, open(PLAN_OUT, 'w'), ensure_ascii=False)
        print('wrote', PLAN_OUT, flush=True)
    print(c21, ang, flush=True)
    print('fails:', fails, flush=True)

if __name__ == '__main__':
    main()
