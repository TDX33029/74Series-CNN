#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Batch driver: route the 131 failed nets with the 6-layer A*, merge on top of v28."""
import json, time, sys, math, os, subprocess, argparse
sys.path.insert(0, '.work_subA_v41')
import astar

PLAN_OUT = '.work_conn_20261213/plan/subA_v41_plan.json'
STATE = '.work_subA_v41/state.json'
POWER = {'GND', '+5V', '+VLED'}

def load_all():
    pads = astar.load_pads()
    M = astar.Maps(pads)
    S = json.load(open('.work_conn_20261213/plan/signal_nets_new.json', encoding='utf-8'))
    V, segs, vias, oknets, failednets = astar.load_v28()
    byk = {}
    byxy = {}
    for p in pads:
        byk[(p['ds'], str(p['pin']))] = p
        byxy[(round(p['x'], 2), round(p['y'], 2))] = p
    return M, S, V, byk, byxy

def net_pads(net, S, byk, byxy):
    out = []
    for e in S[net]:
        p = byk.get((e['conn'], str(int(e['pin']))))
        if p is None:
            p = byxy.get((round(float(e['x']), 2), round(float(e['y']), 2)))
        if p is None:
            return None
        out.append(p)
    return out

def prim(tb, vb, pads, via_cost, max_exp=3000000):
    conn = [pads[0]]
    pend = list(pads[1:])
    lines, vias = [], []
    while pend:
        cands = []
        for ia, a in enumerate(conn):
            for ib, b in enumerate(pend):
                d = abs(a['x'] - b['x']) + abs(a['y'] - b['y'])
                cands.append((d, ia, ib))
        cands.sort()
        ok = False
        for d, ia, ib in cands:
            res = astar.astar(tb, vb, conn[ia], pend[ib], via_cost=via_cost, max_exp=max_exp)
            if res:
                lines += res[0]
                vias += res[1]
                conn.append(pend.pop(ib))
                ok = True
                break
        if not ok:
            return None
    return lines, vias

def build_plan(V, state):
    out = []
    for e in V:
        n = e['net']
        if e['failed'] and n in state and state[n]['status'] == 'ok':
            out.append(dict(net=n, width=6, lines=state[n]['lines'], vias=state[n]['vias'], failed=False))
        else:
            out.append(dict(net=n, width=6, lines=e['lines'], vias=e['vias'], failed=e['failed']))
    return out

def validate(path):
    r1 = subprocess.run([sys.executable, '.work_conn_20261213/plan/check21.py', path],
                        capture_output=True, text=True)
    r2 = subprocess.run([sys.executable, '.work_conn_20261213/plan/angle_check.py', path],
                        capture_output=True, text=True)
    return r1.stdout + r1.stderr, r2.stdout + r2.stderr

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--via', type=float, default=90.0)
    ap.add_argument('--time', type=float, default=6 * 3600)
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--batch', type=int, default=10)
    ap.add_argument('--resume', action='store_true')
    ap.add_argument('--maxexp', type=int, default=3000000)
    args = ap.parse_args()

    t00 = time.time()
    M, S, V, byk, byxy = load_all()
    v28map = {}
    for e in V:
        v28map.setdefault(e['net'], e)
    target = [n for n in S if n not in POWER and len(S[n]) >= 2]
    todo = [n for n in target if v28map[n]['failed']]
    # pad span order (short first)
    def span(n):
        ps = net_pads(n, S, byk, byxy)
        return max(p['x'] for p in ps) - min(p['x'] for p in ps) if ps else 1e9
    todo.sort(key=span)

    state = {}
    if args.resume and os.path.exists(STATE):
        state = json.load(open(STATE, encoding='utf-8'))
        print('resume: %d nets already in state' % len(state), flush=True)
    # rebuild maps from routed state
    for n in todo:
        if n in state and state[n]['status'] == 'ok':
            M.commit(state[n]['lines'], state[n]['vias'])
    print('todo %d, span range %.0f..%.0f' % (len(todo), span(todo[0]), span(todo[-1])), flush=True)

    done = 0
    fails = []
    t_start = time.time()
    for n in todo:
        if n in state:
            continue
        if args.limit and done >= args.limit:
            break
        if time.time() - t_start > args.time:
            print('time budget reached', flush=True)
            break
        ps = net_pads(n, S, byk, byxy)
        if ps is None:
            state[n] = dict(status='fail', why='pad-missing', lines=[], vias=[])
            fails.append(n)
            continue
        tb, vb = M.for_net(ps)
        res = None
        t1 = time.time()
        used = None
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
            print('[%4d/%d] OK   %-42s pads=%d seg=%d via=%d vc=%s %.1fs' %
                  (len([1 for k in state.values() if k['status'] == 'ok']), len(todo), n,
                   len(ps), len(lines), len(vias), used, dt), flush=True)
        else:
            state[n] = dict(status='fail', lines=[], vias=[], t=round(dt, 2))
            fails.append(n)
            print('[----/%d] FAIL %-42s pads=%d %.1fs' % (len(todo), n, len(ps), dt), flush=True)
        done += 1
        json.dump(state, open(STATE, 'w'), ensure_ascii=False)
        if done % args.batch == 0:
            plan = build_plan(V, state)
            tmp = '.work_subA_v41/_cand.json'
            json.dump(plan, open(tmp, 'w'), ensure_ascii=False)
            c21, ang = validate(tmp)
            ok = ('total: 0' in c21) and ('non-HV45: 0' in ang) and ('90deg joints: 0' in ang)
            nok = len([1 for k in state.values() if k['status'] == 'ok'])
            print('--- batch check: legal=%s routed(state)=%d ---' % (ok, nok), flush=True)
            if not ok:
                print(c21[-2000:])
                print(ang[-500:])
            else:
                json.dump(plan, open(PLAN_OUT, 'w'), ensure_ascii=False)
                print('--- wrote %s routed=%d ---' % (PLAN_OUT, len(todo) - len(fails) if False else nok), flush=True)
    # final
    plan = build_plan(V, state)
    tmp = '.work_subA_v41/_cand.json'
    json.dump(plan, open(tmp, 'w'), ensure_ascii=False)
    c21, ang = validate(tmp)
    ok = ('total: 0' in c21) and ('non-HV45: 0' in ang) and ('90deg joints: 0' in ang)
    nok = len([1 for k in state.values() if k['status'] == 'ok'])
    print('FINAL legal=%s routed(state)=%d/%d  elapsed %.0fs' % (ok, nok, len(todo), time.time() - t_start), flush=True)
    print(c21, flush=True)
    print(ang, flush=True)
    if ok:
        json.dump(plan, open(PLAN_OUT, 'w'), ensure_ascii=False)
        print('wrote', PLAN_OUT, flush=True)
    print('failed nets:', len(fails), flush=True)
    for n in fails:
        print('  FAIL', n, flush=True)

if __name__ == '__main__':
    main()
