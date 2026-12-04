#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Re-verify every board's current plan_final.json from scratch.

The verify files in the outdirs cannot be trusted by mtime: plans are copied
with shutil.copy2 (which preserves the source mtime), so an old verify can look
"newer" than the plan it does not describe.  Only a fresh run against the dump
is authoritative, so this script recomputes it for every board and overwrites
both verify file names.

usage: reverify_all.py [N]
"""
import json, os, subprocess, sys, time

VERIFY = '.work_b04r_route_20261202/scripts/verify_plan.py'


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def one(name):
    man = json.load(open('work/campaign_manifest.json', encoding='utf-8'))
    b = next(x for x in man if x['pcb_name'] == name)
    d = b['outdir']
    pf = os.path.join(d, 'plan_final.json')
    if not os.path.exists(pf):
        return name, None
    out = os.path.join(d, 'plan_final_verify.json')
    t0 = time.time()
    subprocess.run([sys.executable, VERIFY, '--dump', b['dump'], '--plan', pf, '--out', out],
                   capture_output=True, timeout=7200)
    v = jl(out)
    e = len(v.get('errors') or [])
    f = len(v.get('failed') or [])
    try:
        plan = jl(pf)
        f = sum(1 for x in plan if x.get('failed') or not x.get('lines'))
    except Exception:
        pass
    # keep the alternate name in sync so no stale copy can win a comparison
    try:
        open(pf + '.verify.json', 'w', encoding='utf-8').write(
            open(out, encoding='utf-8').read())
    except Exception:
        pass
    print(f'{name}: errors={e} failed={f} ({time.time()-t0:.0f}s)', flush=True)
    return name, e


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 3
    if sys.argv[1:2] == ['--one']:
        one(sys.argv[2])
        return
    man = json.load(open('work/campaign_manifest.json', encoding='utf-8'))
    todo = [b['pcb_name'] for b in man
            if os.path.exists(os.path.join(b['outdir'], 'plan_final.json'))]
    running = {}
    while todo or running:
        for k, (p, fo) in list(running.items()):
            if p.poll() is not None:
                fo.close(); running.pop(k)
        while len(running) < n and todo:
            nm = todo.pop(0)
            fo = open(os.path.join('work', nm + '.reverify.stdout'), 'w', encoding='utf-8')
            p = subprocess.Popen([sys.executable, '-u', os.path.abspath(__file__), '--one', nm],
                                 stdout=fo, stderr=subprocess.STDOUT)
            running[nm] = (p, fo)
        time.sleep(5)


if __name__ == '__main__':
    main()
