#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Repair the failed nets of boards that already have a plan.

Difference from route_board's repair rounds: the router is seeded with the
current plan but receives NO --only, so it may rip any neighbour that seals a
pad (the old --only restricted rips to the failed nets themselves, which is why
sealed pads never opened).  Ordering is short-first and every pending edge gets
the full 8M expansion budget.

usage:
  repair_batch.py <manifest.json> [N] [--time SEC] [--boards a,b]
  repair_batch.py --one <manifest.json> <pcb_name> [--time SEC]

A plan is accepted only when it verifies with 0 errors and fewer failed nets
than the current one; the old file is kept as plan_final.json.bak_repair_<ts>.
"""
import json, os, shutil, subprocess, sys, time

ROUTER = '.work_b04r_route_20261202/scripts/router_neg18.py'
VERIFY = '.work_b04r_route_20261202/scripts/verify_plan.py'
NORM = '.work_b04r_all_20261202/normalize_plan.py'
RES = 'work/exp_repair'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1', ROUTE_W='2.0', ROUTE_STEP='11',
           ROUTE_ITER_EXPAND='3000000,8000000,8000000')


def jl(p):
    s = open(p, encoding='utf-8').read()
    i = s.find('{')
    return json.JSONDecoder().raw_decode(s[i:])[0]


def verdict(dump, plan, out):
    subprocess.run([sys.executable, VERIFY, '--dump', dump, '--plan', plan,
                    '--out', out], capture_output=True, timeout=1800)
    d = jl(out)
    return len(d.get('errors') or []), len(d.get('failed') or [])


def repair_one(b, tsec):
    name, outdir, dump = b['pcb_name'], b['outdir'], b['dump']
    pf = os.path.join(outdir, 'plan_final.json')
    raw = os.path.join(RES, name + '.plan_raw.json')
    norm = os.path.join(RES, name + '.plan_norm.json')
    log = os.path.join(RES, name + '.log')
    with open(log, 'w', encoding='utf-8') as fh:
        subprocess.run([sys.executable, '-u', ROUTER, '--model', dump, '--out', raw,
                        '--report', os.path.join(RES, name + '.report.json'),
                        '--seed', pf, '--iters', '5', '--time', str(tsec),
                        '--rip-max', '8'], stdout=fh, stderr=subprocess.STDOUT, env=ENV)
    if not os.path.exists(raw):
        return {'board': name, 'result': 'router-failed'}
    subprocess.run([sys.executable, NORM, raw, norm], capture_output=True)
    e_new, f_new = verdict(dump, norm, norm + '.verify.json')
    e_old, f_old = verdict(dump, pf, os.path.join(RES, name + '.old_verify.json'))
    rec = {'board': name, 'old_errors': e_old, 'old_failed': f_old,
           'new_errors': e_new, 'new_failed': f_new}
    if e_new == 0 and f_new < f_old:
        shutil.copy2(pf, pf + '.bak_repair_' + time.strftime('%Y%m%d_%H%M%S'))
        shutil.copy2(norm, pf)
        rec['result'] = 'accepted'
    else:
        rec['result'] = 'kept-old'
    return rec


def eligible(man):
    out = []
    for b in man:
        d = b['outdir']
        if not os.path.exists(os.path.join(d, 'plan_final.json')):
            continue
        if os.path.exists(os.path.join('work', 'B05A-2', 'BLOCKED.json')) and \
                b['pcb_name'] == 'B05A-2_POOL1_PCB':
            continue
        out.append(b)
    return out


def main():
    args = sys.argv[1:]
    os.makedirs(RES, exist_ok=True)
    if args and args[0] == '--one':
        man = json.load(open(args[1], encoding='utf-8'))
        name = args[2]
        tsec = int(args[args.index('--time') + 1]) if '--time' in args else 2400
        b = next(x for x in man if x['pcb_name'] == name)
        print(json.dumps(repair_one(b, tsec), ensure_ascii=False), flush=True)
        return
    man = json.load(open(args[0], encoding='utf-8'))
    n = int(args[1]) if len(args) > 1 and args[1].isdigit() else 6
    tsec = int(args[args.index('--time') + 1]) if '--time' in args else 2400
    only = None
    if '--boards' in args:
        only = {x.strip() for x in args[args.index('--boards') + 1].split(',') if x.strip()}
    todo = [b for b in eligible(man) if not only or b['pcb_name'] in only]
    print(f'boards to repair: {len(todo)}', flush=True)
    running = {}
    done = 0
    while todo or running:
        for k, (p, b, fo) in list(running.items()):
            if p.poll() is not None:
                fo.close()
                running.pop(k)
                done += 1
                print(f'[{time.strftime("%H:%M")}] finished {k} ({done}/{len(todo)+done})',
                      flush=True)
        while len(running) < n and todo:
            b = todo.pop(0)
            fo = open(os.path.join(RES, b['pcb_name'] + '.result.json'), 'w', encoding='utf-8')
            p = subprocess.Popen([sys.executable, '-u', os.path.abspath(__file__), '--one',
                                  os.path.abspath(args[0]), b['pcb_name'],
                                  '--time', str(tsec)], stdout=fo, stderr=subprocess.STDOUT)
            running[b['pcb_name']] = (p, b, fo)
            print(f'[{time.strftime("%H:%M")}] start {b["pcb_name"]}', flush=True)
        time.sleep(5)


if __name__ == '__main__':
    main()
