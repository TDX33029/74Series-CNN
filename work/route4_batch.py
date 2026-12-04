#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Fresh 11-mil re-route of every board (offline, EDA untouched).

Why: the 2026-11/12 campaign ran the router with --step 10.  A 6-mil track with
4.02-mil clearance needs a 10.02-mil pitch, so a 10-mil grid can only place
parallel tracks every 20 mil -- exactly half the copper density the design
rules allow.  Every existing plan is a 10-grid plan (all coordinates are
multiples of 10).  Routes made on a 4-mil grid can use a 12-mil pitch.

This script does NOT touch plan_final.json.  It writes the new plan to
work/route4/<board>.plan.json and a comparison record; acceptance is a later,
explicit step.

usage: route4_batch.py <manifest.json> [N] [--time SEC] [--boards a,b] [--only-missing]
"""
import json, os, subprocess, sys, time

ROUTER = '.work_b04r_route_20261202/scripts/router_neg18.py'
VERIFY = '.work_b04r_route_20261202/scripts/verify_plan.py'
NORM = '.work_b04r_all_20261202/normalize_plan.py'
RES = os.environ.get('ROUTE4_RES', 'work/route4')
ENV = dict(os.environ, MSYS_NO_PATHCONV='1', ROUTE_W='2.0', ROUTE_STEP='11',
           ROUTE_ITER_EXPAND=os.environ.get('W_ITER', '1500000,4000000,8000000,8000000'),
           ROUTE_MAX_EXPAND=os.environ.get('W_MAX', '8000000'),
           ROUTE_PASS0_FULL=os.environ.get('W_FULL', '4000000'),
           ROUTE_PASS0_MID=os.environ.get('W_MID', '1000000'),
           ROUTE_PASS0_EXPAND=os.environ.get('W_P0', '250000'))
RIP_MAX = os.environ.get('W_RIPMAX', '8')
RIP_R = os.environ.get('W_RIPR', '')
ITERS = os.environ.get('W_ITERS', '6')


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def failed_count(plan_path, dump):
    """(failed nets, verify errors) for a plan; failed counts nets without lines."""
    v = plan_path + '.verify.json'
    subprocess.run([sys.executable, VERIFY, '--dump', dump, '--plan', plan_path,
                    '--out', v], capture_output=True, timeout=3600)
    try:
        errs = len(jl(v).get('errors') or [])
    except Exception:
        errs = -1
    try:
        plan = jl(plan_path)
        bad = sum(1 for e in plan if e.get('failed') or not e.get('lines'))
    except Exception:
        bad = -1
    return bad, errs


def one(man_path, name, tsec):
    man = json.load(open(man_path, encoding='utf-8'))
    b = next(x for x in man if x['pcb_name'] == name)
    dump = b['dump']
    raw = os.path.join(RES, name + '.raw.json')
    norm = os.path.join(RES, name + '.plan.json')
    log = os.path.join(RES, name + '.log')
    t0 = time.time()
    cmd = [sys.executable, '-u', ROUTER, '--model', dump, '--out', raw,
           '--report', os.path.join(RES, name + '.report.json'),
           '--iters', ITERS, '--time', str(tsec), '--rip-max', RIP_MAX]
    if RIP_R:
        cmd += ['--rip-radius', RIP_R]
    with open(log, 'w', encoding='utf-8') as fh:
        subprocess.run(cmd, stdout=fh, stderr=subprocess.STDOUT, env=ENV)
    if not os.path.exists(raw):
        return {'board': name, 'result': 'router-failed', 'sec': round(time.time() - t0)}
    subprocess.run([sys.executable, NORM, raw, norm], capture_output=True)
    n_new, e_new = failed_count(norm, dump)
    old_pf = os.path.join(b['outdir'], 'plan_final.json')
    rec = {'board': name, 'new_failed': n_new, 'new_errors': e_new,
           'sec': round(time.time() - t0)}
    if os.path.exists(old_pf):
        n_old, e_old = failed_count(old_pf, dump)
        rec['old_failed'] = n_old
        rec['old_errors'] = e_old
        rec['result'] = 'better' if (e_new == 0 and n_new < n_old) else 'worse'
    else:
        rec['result'] = 'new-plan' if e_new == 0 else 'new-plan-bad'
    json.dump(rec, open(os.path.join(RES, name + '.result.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print(json.dumps(rec, ensure_ascii=False), flush=True)
    return rec


def main():
    args = sys.argv[1:]
    os.makedirs(RES, exist_ok=True)
    if args and args[0] == '--one':
        one(args[1], args[2], int(args[3]))
        return
    man_path = args[0]
    man = json.load(open(man_path, encoding='utf-8'))
    n = int(args[1]) if len(args) > 1 and args[1].isdigit() else 6
    tsec = int(args[args.index('--time') + 1]) if '--time' in args else 3000
    only = None
    if '--boards' in args:
        only = {x.strip() for x in args[args.index('--boards') + 1].split(',') if x.strip()}
    todo = []
    for b in man:
        if only and b['pcb_name'] not in only:
            continue
        if os.path.exists(os.path.join(RES, b['pcb_name'] + '.result.json')):
            continue
        if not (b['dump'] and os.path.exists(b['dump'])):
            continue
        todo.append(b['pcb_name'])
    print(f'boards to route: {len(todo)}', flush=True)
    running = {}
    while todo or running:
        for k, (p, fo) in list(running.items()):
            if p.poll() is not None:
                fo.close()
                running.pop(k)
                print(f'[{time.strftime("%H:%M")}] done {k}', flush=True)
        while len(running) < n and todo:
            nm = todo.pop(0)
            fo = open(os.path.join(RES, nm + '.stdout'), 'w', encoding='utf-8')
            p = subprocess.Popen([sys.executable, '-u', os.path.abspath(__file__), '--one',
                                  os.path.abspath(man_path), nm, str(tsec)],
                                 stdout=fo, stderr=subprocess.STDOUT)
            running[nm] = (p, fo)
            print(f'[{time.strftime("%H:%M")}] start {nm}', flush=True)
        time.sleep(10)


if __name__ == '__main__':
    main()
