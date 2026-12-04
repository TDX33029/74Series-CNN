#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Apply a one-net plan to a board that is already written (clearance touch-up).

After a full-band write, one or two nets can sit 0.1 mil inside the real rule
because the router's pad model is slightly smaller than the editor's (K63).
Rewriting the whole board for that is wasteful: plan-apply replaces only the
nets listed in the plan file, so a single-entry plan fixes exactly one net and
leaves the rest of the copper untouched (`otherNetsIntact`).

usage: apply_one_net.py <board> <one_net_plan.json>
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
sys.path.insert(0, BASE)
sys.path.insert(0, 'work')
from edalock import eda_lock       # noqa: E402
from mywin import my_window         # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
LAP = '0=1,1=2,2=15,3=16,4=17,5=18'
MANIFESTS = ('work/campaign_manifest.json',
             '.work_b04r_all_20261202/manifest_route.json')


def jl(txt):
    i = txt.find('{')
    return json.JSONDecoder().raw_decode(txt[i:])[0] if i >= 0 else None


def call(args, timeout=1800, tries=2):
    w = my_window()
    last = ''
    for _ in range(tries):
        r = subprocess.run(['easyeda'] + args + ['--window', w], capture_output=True,
                           text=True, encoding='utf-8', errors='replace', env=ENV,
                           timeout=timeout)
        last = (r.stdout or '') + (r.stderr or '')
        if r.returncode == 0:
            return r.returncode, last
        time.sleep(5)
    return rc if 'rc' in dir() else 1, last


def main():
    name, plan = sys.argv[1], sys.argv[2]
    b = None
    for mp in MANIFESTS:
        for x in json.load(open(mp, encoding='utf-8')):
            if x['pcb_name'] == name:
                b = x
    if not b:
        raise SystemExit('board not found: ' + name)
    proj, pcb = b['project_uuid'], b['pcb']
    common = ['--project', proj, '--doc', pcb]
    nets = [e['net'] for e in json.load(open(plan, encoding='utf-8'))]
    print('%s: applying %d net(s): %s' % (name, len(nets), nets), flush=True)
    with eda_lock(timeout=14400, tag='one_net'):
        rc, txt = call(['project', 'info'], timeout=180)
        d = jl(txt) or {}
        ctx = d.get('context') or {}
        if ctx.get('projectUuid') != proj:
            call(['project', 'open', '--project-uuid', proj,
                  '--allow-discard-unsaved', '--skip-version-check'], timeout=600)
            call(['doc', 'open', pcb, '--project', proj], timeout=600)
        # K52: after any earlier rip-up the engine still holds the old copper and
        # its length check rejects a correct plan.  Settle the document first.
        call(['pcb', 'save'] + common, timeout=900)
        call(['doc', 'reload'] + common, timeout=900)
        rc, txt = call(['pcb', 'plan-apply', '--plan', plan, '--project-uuid', proj,
                        '--layer-map', LAP, '--passes', '2'] + common, timeout=3600)
        out = plan + '.applied.txt'
        open(out, 'w', encoding='utf-8').write(txt)
        print('   plan-apply rc=%d' % rc, flush=True)
        call(['pcb', 'save'] + common, timeout=900)
        call(['doc', 'reload'] + common, timeout=900)
        rc, txt = call(['pcb', 'drc'] + common, timeout=3600)
        open(plan + '.drc.txt', 'w', encoding='utf-8').write(txt)
        d = jl(txt) or {}
        rows = []

        def walk(n):
            if isinstance(n, list):
                for x in n:
                    walk(x)
            elif isinstance(n, dict):
                if n.get('errorType'):
                    rows.append(n)
                for v in n.values():
                    walk(v)
        walk(d.get('result') or {})
        summ = {}
        for r in rows:
            summ[r['errorType']] = summ.get(r['errorType'], 0) + 1
        print('   drc: %s' % summ, flush=True)
        return 0 if not summ.get('Clearance Error') else 1


if __name__ == '__main__':
    sys.exit(main())
