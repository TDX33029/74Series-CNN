#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Repair boards whose plan still has clearance errors, then mark them ready.

For every board with route_summary.errors > 0 (and no successful apply):
  - collect nets from error_list (+ optionally failed nets near the errors)
  - re-route just those nets with ROUTE_PAD_INFLATE=14 and rip-up
  - verify; if errors == 0 -> write plan_final.json + route_summary.errors = 0

usage: repair_worker.py [--max-rounds 4] [--time 900]
"""
import argparse, json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
ROUTER = '.work_b04r_route_20261202/scripts/router_neg18.py'
VERIFY = '.work_b04r_route_20261202/scripts/verify_plan.py'
NORM = '.work_b04r_all_20261202/normalize_plan.py'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def run(cmd, env_extra=None, timeout=3600):
    env = dict(ENV)
    if env_extra:
        env.update(env_extra)
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                           errors='replace', env=env, timeout=timeout)
        return r.returncode, r.stdout + r.stderr
    except subprocess.TimeoutExpired as e:
        return 124, (e.stdout or '') + 'TIMEOUT'


def jload(p):
    with open(p, encoding='utf-8') as f:
        return json.load(f)


def bad_nets(errs):
    out = set()
    for e in errs:
        head = e.split(':')[0].strip()
        if '//B04_' in head:
            a, c = head.split('//B04_', 1)
            out.add(a)
            out.add('/B04_' + c)
        elif head:
            out.add(head.split('/ ')[0].strip())
    return out


def verify(dump, plan, out):
    rc, so = run([sys.executable, VERIFY, '--dump', dump, '--plan', plan, '--out', out])
    try:
        return jload(out)
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--max-rounds', type=int, default=5)
    ap.add_argument('--time', type=int, default=900)
    args = ap.parse_args()
    done = set()
    while True:
        work = []
        for d in sorted(os.listdir(os.path.join(BASE, 'out'))):
            p = os.path.join(BASE, 'out', d)
            if not os.path.isdir(p):
                continue
            rs = os.path.join(p, 'route_summary.json')
            if not os.path.exists(rs) or d in done:
                continue
            ap_s = os.path.join(p, 'apply_apply_summary.json')
            try:
                s = jload(rs)
            except Exception:
                continue
            nfail = len(s.get('failed_nets') or [])
            if isinstance(s.get('errors'), int) and s['errors'] == 0 and nfail <= 8:
                continue
            gv = os.path.join(p, 'repair_giveup.json')
            if os.path.exists(gv) and time.time() - os.path.getmtime(gv) < 1800:
                continue
            if os.path.exists(ap_s):
                try:
                    if isinstance(jload(ap_s).get('tracks'), int):
                        continue
                except Exception:
                    pass
            dump = None
            man = jload(os.path.join(BASE, 'boards_manifest.json'))
            for b in man:
                if os.path.basename(b['outdir']) == d:
                    dump = b['dump']
                    break
            if dump and os.path.exists(dump):
                work.append((d, p, dump, s))
        if not work:
            print('REPAIRDONE', flush=True)
            break
        for d, p, dump, s in work:
            print(f'=== repair {d} errors={s.get("errors")}', flush=True)
            cur = os.path.join(p, 'plan_final.json')
            if not os.path.exists(cur):
                cur = os.path.join(p, 'plan_n1.json')
            # never regress: the incoming plan defines the score to beat
            nf_in = len(s.get('failed_nets') or [])
            best = (int(s.get('errors') or 0) + 2 * nf_in, None, None)
            for rnd in range(args.max_rounds):
                plan = jload(cur)
                errs = s.get('error_list') or []
                # clearance errors first: a board can only be written when they
                # are zero, and adding unrouted nets to the same reroute pass
                # makes the router tear up more copper than it fixes.
                if errs:
                    pend = bad_nets(errs)
                else:
                    pend = set(s.get('failed_nets') or [])
                pend = {n for n in pend if any(e['net'] == n for e in plan)}
                if not pend:
                    print('  no nets to repair', flush=True)
                    break
                seed = [dict(e, lines=[], vias=[], failed=True) if e['net'] in pend else e
                        for e in plan]
                sp = os.path.join(p, f'repair_seed{rnd}.json')
                json.dump(seed, open(sp, 'w'), ensure_ascii=False)
                op = os.path.join(p, f'repair_only{rnd}.json')
                json.dump(sorted(pend), open(op, 'w'))
                out = os.path.join(p, f'repair_r{rnd}.json')
                rep = os.path.join(p, f'repair_rep{rnd}.json')
                rc, so = run([sys.executable, ROUTER, '--model', dump, '--out', out,
                              '--report', rep, '--seed', sp, '--only', op,
                              '--iters', '4', '--rip-max', '6', '--time', str(args.time)],
                             {'ROUTE_STEP': '10', 'ROUTE_MAX_EXPAND': '8000000',
                              'ROUTE_PAD_INFLATE': '14'}, timeout=args.time + 2400)
                if not os.path.exists(out):
                    print('  router failed', so[-120:], flush=True)
                    continue
                norm = os.path.join(p, f'repair_n{rnd}.json')
                run([sys.executable, NORM, out, norm])
                v = verify(dump, norm, os.path.join(p, f'repair_ver{rnd}.json'))
                if v is None:
                    continue
                ne = len(v['errors'])
                print(f'  round {rnd}: errors {ne} failed {len(v.get("failed", []))}', flush=True)
                score = ne + 2 * len(v.get('failed', []))
                if best is None or score < best[0]:
                    best = (score, norm, v)
                    cur = norm
                    s = dict(s, errors=ne, error_list=v['errors'][:20],
                             failed=len(v.get('failed', [])),
                             failed_nets=v.get('failed', []))
                if ne == 0:
                    break
            if best[1]:
                json.dump(jload(best[1]), open(os.path.join(p, 'plan_final.json'), 'w'),
                          ensure_ascii=False)
                s['errors'] = len(best[2]['errors'])
                s['error_list'] = best[2]['errors'][:20]
                s['failed'] = len(best[2].get('failed', []))
                s['failed_nets'] = best[2].get('failed', [])
                json.dump(s, open(os.path.join(p, 'route_summary.json'), 'w'),
                          ensure_ascii=False, indent=1)
                print(f'  -> errors={s["errors"]} failed={s["failed"]}', flush=True)
                if best[1] and (s['errors'] > 0 or s['failed'] > 8):
                    json.dump({'at': time.strftime('%H:%M:%S'),
                               'errors': s['errors'], 'failed': s['failed']},
                              open(os.path.join(p, 'repair_giveup.json'), 'w'))
            done.add(d)
        time.sleep(5)


if __name__ == '__main__':
    main()
