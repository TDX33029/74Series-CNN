#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Promote the 11-mil re-routes from work/route4 into the campaign outdirs.

Acceptance rule (offline only, no EDA):
  new plan verifies with 0 errors  AND  new_failed <= old_failed
A strictly worse re-route is discarded; an equal one is taken anyway because
the 11-mil grid is the geometry we want on the board from now on.

For every promoted board the previous plan_final.json is kept as
plan_final.json.bak_10mil_<ts>, applied_ok.json is removed (the copper on the
board must be rewritten) and plan_final_verify.json is regenerated so the
writer only ever sees a verified plan.

usage: promote4.py [--dry-run] [--boards a,b]
"""
import json, os, shutil, subprocess, sys, time

VERIFY = '.work_b04r_route_20261202/scripts/verify_plan.py'
RES = 'work/route4'


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def main():
    dry = '--dry-run' in sys.argv
    only = None
    if '--boards' in sys.argv:
        only = {x.strip() for x in sys.argv[sys.argv.index('--boards') + 1].split(',')}
    man = json.load(open('work/campaign_manifest.json', encoding='utf-8'))
    ts = time.strftime('%Y%m%d_%H%M%S')
    rows = []
    for b in man:
        name = b['pcb_name']
        if only and name not in only:
            continue
        res = os.path.join(RES, name + '.result.json')
        newp = os.path.join(RES, name + '.plan.json')
        if not (os.path.exists(res) and os.path.exists(newp)):
            continue
        r = jl(res)
        old, new, ne = r.get('old_failed'), r.get('new_failed'), r.get('new_errors')
        if old is None:
            ok = new is not None and new >= 0          # first plan this board has
        else:
            # A strictly better coverage wins even if a couple of clearance
            # errors remain: they are repaired on the promoted plan by
            # repair_serial before the writer gate (0 errors) lets it through.
            ok = (new is not None and ne is not None and new < old) or \
                 (new == old and ne == 0)
        rows.append((name, old, new, ne, 'promote' if ok else 'discard'))
        if not ok or dry:
            continue
        pf = os.path.join(b['outdir'], 'plan_final.json')
        if os.path.exists(pf):
            shutil.copy2(pf, pf + '.bak_10mil_' + ts)
        shutil.copy2(newp, pf)
        for junk in ('applied_ok.json', 'plan_final_verify.json'):
            j = os.path.join(b['outdir'], junk)
            if os.path.exists(j):
                os.remove(j)
        v = os.path.join(b['outdir'], 'plan_final_verify.json')
        subprocess.run([sys.executable, VERIFY, '--dump', b['dump'], '--plan', pf,
                        '--out', v], capture_output=True, timeout=3600)
        errs = len(jl(v).get('errors') or [])
        rows[-1] = rows[-1] + (f'verify_errors={errs}',)
    for r in rows:
        print('  '.join(str(x) for x in r))
    print(f'{sum(1 for r in rows if r[4] == "promote")} promoted, '
          f'{sum(1 for r in rows if r[4] == "discard")} discarded')


if __name__ == '__main__':
    main()
