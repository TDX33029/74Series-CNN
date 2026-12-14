# -*- coding: utf-8 -*-
"""Pick the best candidate plan, validate it with the official checkers, install it.
usage: python finalize.py cand1.json cand2.json ...
Selection: max routed signal nets, subject to check21 total==0 and angle_check 0/0.
"""
import json, subprocess, sys, os, shutil

PLAN_DIR = os.path.join('.', '.work_conn_20261213', 'plan')
OUT = os.path.join(PLAN_DIR, 'subB_flash_plan.json')
POWER = {'GND', '+5V', '+VLED'}

def stats(pf):
    d = json.load(open(pf, encoding='utf-8'))
    routed = [e for e in d if not e['failed'] and e['lines']]
    segs = sum(len(e['lines']) for e in routed)
    vias = sum(len(e['vias']) for e in routed)
    return len(routed), segs, vias

def run_chk(script, pf):
    r = subprocess.run([sys.executable, os.path.join(PLAN_DIR, script), pf],
                       capture_output=True, text=True)
    return r.stdout + r.stderr

best = None
rows = []
for pf in sys.argv[1:]:
    if not os.path.exists(pf):
        continue
    n, s, v = stats(pf)
    out21 = run_chk('check21.py', pf)
    outang = run_chk('angle_check.py', pf)
    tot = None
    for line in out21.splitlines():
        if line.startswith('errs:'):
            tot = int(line.split('total:')[1].strip())
    ok_ang = ('non-HV45: 0' in outang and '90deg joints: 0' in outang)
    rows.append((pf, n, s, v, tot, ok_ang))
    print('%-52s routed=%3d segs=%6d vias=%4d chk21_total=%s angle_ok=%s' % (pf, n, s, v, tot, ok_ang))
    if tot == 0 and ok_ang:
        if best is None or n > best[1]:
            best = (pf, n, s, v)

if best is None:
    print('NO VALID CANDIDATE')
    sys.exit(1)
print('\nBEST: %s routed=%d segs=%d vias=%d' % best)
shutil.copyfile(best[0], OUT)
print('installed ->', OUT)
