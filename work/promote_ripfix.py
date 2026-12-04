#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Promote work/first candidates that only fail on a few clearance errors.

Some --first runs come back with far fewer unrouted nets but 1-4 clearance
errors, so first_once keeps the old plan.  The violating nets are cheap to
re-route: install the candidate, run ripfix_batch (tighter inflations, neighbour
rips allowed), keep it only if the result has 0 errors and fewer failures.

usage: promote_ripfix.py <manifest.json> [--boards a,b] [--time SEC]
"""
import json, os, shutil, subprocess, sys, time

VERIFY = '.work_b04r_route_20261202/scripts/verify_plan.py'
RES = 'work/ripfix2'


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def counts(dump, plan, out):
    subprocess.run([sys.executable, VERIFY, '--dump', dump, '--plan', plan, '--out', out],
                   capture_output=True, timeout=7200)
    v = jl(out)
    return len(v.get('errors') or []), sum(1 for e in jl(plan)
                                            if e.get('failed') or not e.get('lines'))


def main():
    man = json.load(open(sys.argv[1], encoding='utf-8'))
    only = None
    if '--boards' in sys.argv:
        only = {x.strip() for x in sys.argv[sys.argv.index('--boards') + 1].split(',')}
    tsec = int(sys.argv[sys.argv.index('--time') + 1]) if '--time' in sys.argv else 2400
    os.makedirs(RES, exist_ok=True)
    todo = []
    for b in man:
        name = b['pcb_name']
        if only and name not in only:
            continue
        rp = os.path.join('work', 'first', name + '.result.json')
        cp = os.path.join('work', 'first', name + '.plan.json')
        if not (os.path.exists(rp) and os.path.exists(cp)):
            continue
        r = jl(rp)
        if r.get('result') != 'kept-old':
            continue
        if r.get('failed_after') is None or r.get('failed_before') is None:
            continue
        if r['failed_after'] >= r['failed_before'] or r['errors_after'] > 6:
            continue
        todo.append((name, b, r))
    print('candidates to retry:', [(t[0], t[2]['failed_before'], t[2]['failed_after'])
                                   for t in todo], flush=True)
    for name, b, r in todo:
        pf = os.path.join(b['outdir'], 'plan_final.json')
        v = os.path.join(b['outdir'], 'plan_final_verify.json')
        bak = pf + '.bak_promote_' + time.strftime('%H%M%S')
        shutil.copy2(pf, bak)
        shutil.copy2(os.path.join('work', 'first', name + '.plan.json'), pf)
        subprocess.run([sys.executable, VERIFY, '--dump', b['dump'], '--plan', pf,
                        '--out', v], capture_output=True, timeout=7200)
        print(f'{name}: candidate installed ({r["failed_after"]} failed)', flush=True)
        subprocess.run([sys.executable, '-u', 'work/ripfix_batch.py', '1',
                        '--time', str(tsec), '--boards', name],
                       capture_output=True, timeout=tsec + 3600)
        e, f = counts(b['dump'], pf, v)
        ok = (e == 0 and f < (r['failed_before'] or 10 ** 9))
        print(f'{name}: after ripfix failed={f} errors={e} -> '
              f'{"KEPT" if ok else "ROLLED BACK"}', flush=True)
        if not ok:
            shutil.copy2(bak, pf)
            counts(b['dump'], pf, v)
        else:
            m = os.path.join(b['outdir'], 'applied_ok.json')
            if os.path.exists(m):
                os.remove(m)
        print(f'{name}: final verify errors={f and e or e} failed={f}', flush=True)


if __name__ == '__main__':
    main()
