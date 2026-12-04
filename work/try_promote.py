#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Promote a candidate plan through clearance repair, keeping the old one if it fails.

A --first run often leaves a plan with far fewer unrouted nets but a couple of
clearance errors (B07A-2: 24 -> 1 failed, 4 errors).  fix_clearance.py repairs
exactly those, so the candidate can still win.

  1. back up plan_final.json
  2. install the candidate (from work/first/<board>.plan.json)
  3. run fix_clearance.py for that board
  4. verify: errors must be 0 and failed must beat the old plan, else roll back

usage: try_promote.py <candidate_dir> <board>[,<board>...]
"""
import json, os, shutil, subprocess, sys, time

VERIFY = '.work_b04r_route_20261202/scripts/verify_plan.py'
FIX = 'work/fix_clearance.py'


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def counts(dump, plan, out):
    subprocess.run([sys.executable, VERIFY, '--dump', dump, '--plan', plan, '--out', out],
                   capture_output=True, timeout=7200)
    try:
        v = jl(out)
        errs = len(v.get('errors') or [])
    except Exception:
        errs = -1
    try:
        bad = sum(1 for e in jl(plan) if e.get('failed') or not e.get('lines'))
    except Exception:
        bad = -1
    return errs, bad


def main():
    cand_dir = sys.argv[1]
    names = sys.argv[2].split(',')
    man = json.load(open('work/campaign_manifest.json', encoding='utf-8'))
    for name in names:
        b = next((x for x in man if x['pcb_name'] == name), None)
        if not b:
            print(f'{name}: not in manifest')
            continue
        pf = os.path.join(b['outdir'], 'plan_final.json')
        cand = os.path.join(cand_dir, name + '.plan.json')
        if not os.path.exists(cand):
            print(f'{name}: no candidate')
            continue
        e_old, f_old = counts(b['dump'], pf, os.path.join(cand_dir, name + '.old_v.json'))
        bak = pf + '.bak_try_' + time.strftime('%Y%m%d_%H%M%S')
        shutil.copy2(pf, bak)
        shutil.copy2(cand, pf)
        print(f'{name}: installed candidate (old failed={f_old}), running fix_clearance',
              flush=True)
        subprocess.run([sys.executable, '-u', FIX, '--boards', name],
                       capture_output=True, timeout=7200)
        e_new, f_new = counts(b['dump'], pf, os.path.join(b['outdir'],
                                                          'plan_final_verify.json'))
        print(f'{name}: after repair failed={f_new} errors={e_new}', flush=True)
        if e_new == 0 and f_new is not None and f_old is not None and f_new < f_old:
            print(f'{name}: KEPT (failed {f_old} -> {f_new})', flush=True)
            # a changed plan invalidates the old apply marker
            for m in ('applied_ok.json',):
                p = os.path.join(b['outdir'], m)
                if os.path.exists(p):
                    os.remove(p)
        else:
            shutil.copy2(bak, pf)
            counts(b['dump'], pf, os.path.join(b['outdir'], 'plan_final_verify.json'))
            print(f'{name}: ROLLED BACK', flush=True)


if __name__ == '__main__':
    main()
