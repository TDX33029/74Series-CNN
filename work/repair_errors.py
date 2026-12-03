#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Clear the last few clearance errors of promoted plans.

verify_plan names the offending net before the colon; those nets are re-routed
one at a time against the rest of the plan with the inflations tightened to the
true rule (K63): pad 12, via-track 21.5, track 10.6 (10.6 keeps the 11-mil
pitch legal, 14.5 would forbid it).  A net is only kept if the whole plan then
verifies with fewer errors and no extra failures.

usage: repair_errors.py [--boards a,b] [--dry]
"""
import json, os, subprocess, sys

VERIFY = '.work_b04r_route_20261202/scripts/verify_plan.py'
REPAIR = 'work/repair_serial.py'


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def err_nets(errs):
    out = []
    for e in errs:
        n = e.split(':')[0].strip()
        if n and n not in out:
            out.append(n)
    return out


def verify(dump, plan, out):
    subprocess.run([sys.executable, VERIFY, '--dump', dump, '--plan', plan, '--out', out],
                   capture_output=True, timeout=3600)
    return jl(out)


def main():
    dry = '--dry' in sys.argv
    only = None
    if '--boards' in sys.argv:
        only = {x.strip() for x in sys.argv[sys.argv.index('--boards') + 1].split(',')}
    man = json.load(open('work/campaign_manifest.json', encoding='utf-8'))
    for b in man:
        name = b['pcb_name']
        if only and name not in only:
            continue
        if name == 'B05A-2_POOL1_PCB' and \
                os.path.exists(os.path.join('work', 'B05A-2', 'BLOCKED.json')):
            continue
        pf = os.path.join(b['outdir'], 'plan_final.json')
        if not os.path.exists(pf):
            continue
        v = verify(b['dump'], pf, pf + '.verify.json')
        errs = v.get('errors') or []
        if not errs:
            print(f'{name}: clean ({len(v.get("failed") or [])} failed)', flush=True)
            continue
        nets = err_nets(errs)
        print(f'{name}: {len(errs)} errors on {len(nets)} nets -> {nets}', flush=True)
        if dry:
            continue
        tgt = os.path.join(b['outdir'], 'repair_targets.json')
        json.dump(nets, open(tgt, 'w', encoding='utf-8'), ensure_ascii=False)
        out = os.path.join(b['outdir'], 'plan_repaired.json')
        r = subprocess.run([sys.executable, '-u', REPAIR, b['dump'], pf, out, tgt,
                            '--pad-inflate', '12', '--via-trk-inflate', '21.5',
                            '--track-inflate', '10.6', '--via-inflate', '30',
                            '--limit', '8000000'],
                           capture_output=True, text=True, encoding='utf-8', errors='replace')
        open(os.path.join(b['outdir'], 'repair.log'), 'w', encoding='utf-8').write(
            (r.stdout or '') + (r.stderr or ''))
        if not os.path.exists(out):
            print('  repair produced nothing (see repair.log)', flush=True)
            continue
        v2 = verify(b['dump'], out, out + '.verify.json')
        e2 = len(v2.get('errors') or [])
        f1, f2 = len(v.get('failed') or []), len(v2.get('failed') or [])
        print(f'  errors {len(errs)} -> {e2}, failed {f1} -> {f2}', flush=True)
        if e2 < len(errs) and f2 <= f1:
            import shutil
            shutil.copy2(pf, pf + '.bak_repaire')
            shutil.copy2(out, pf)
            shutil.copy2(out + '.verify.json', pf + '.verify.json')
            print('  accepted', flush=True)


if __name__ == '__main__':
    main()
