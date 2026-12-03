#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Re-route the nets that still violate clearance, allowing neighbour rips.

Seeding the router with the plan minus those nets makes them "pending", and
without --only the router may rip any neighbour that seals them (the --only
flag used to forbid exactly that).  The model is generated with the inflations
tightened toward the true rules so the new copper stays legal.

usage: ripfix_batch.py [N] [--time SEC] [--boards a,b]
"""
import json, os, subprocess, sys, time

ROUTER = '.work_b04r_route_20261202/scripts/router_neg18.py'
VERIFY = '.work_b04r_route_20261202/scripts/verify_plan.py'
NORM = '.work_b04r_all_20261202/normalize_plan.py'
RES = 'work/ripfix'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1', ROUTE_W='2.0', ROUTE_STEP='11',
           ROUTE_PAD_INFLATE='12', ROUTE_TRACK_INFLATE='10.6',
           ROUTE_VIA_TRK_INFLATE='21.5', ROUTE_ITER_EXPAND='3000000,8000000,8000000')


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def verify(dump, plan, out):
    subprocess.run([sys.executable, VERIFY, '--dump', dump, '--plan', plan, '--out', out],
                   capture_output=True, timeout=7200)
    return jl(out)


def one(name, tsec):
    man = json.load(open('work/campaign_manifest.json', encoding='utf-8'))
    b = next(x for x in man if x['pcb_name'] == name)
    pf = os.path.join(b['outdir'], 'plan_final.json')
    plan = jl(pf)
    v = verify(b['dump'], pf, os.path.join(RES, name + '.before.verify.json'))
    errs = v.get('errors') or []
    nets = []
    for e in errs:
        n = e.split(':')[0].strip()
        if n and n not in nets:
            nets.append(n)
    if not nets:
        return {'board': name, 'result': 'no-errors'}
    seed = [dict(e, lines=[], vias=[], failed=True) if e['net'] in set(nets) else e
            for e in plan]
    sp = os.path.join(RES, name + '.seed.json')
    json.dump(seed, open(sp, 'w', encoding='utf-8'), ensure_ascii=False)
    raw = os.path.join(RES, name + '.raw.json')
    log = os.path.join(RES, name + '.log')
    t0 = time.time()
    with open(log, 'w', encoding='utf-8') as fh:
        subprocess.run([sys.executable, '-u', ROUTER, '--model', b['dump'], '--out', raw,
                        '--report', os.path.join(RES, name + '.report.json'),
                        '--seed', sp, '--iters', '4', '--time', str(tsec),
                        '--rip-max', '8'], stdout=fh, stderr=subprocess.STDOUT, env=ENV)
    if not os.path.exists(raw):
        return {'board': name, 'result': 'router-failed', 'sec': round(time.time() - t0)}
    norm = os.path.join(RES, name + '.plan.json')
    subprocess.run([sys.executable, NORM, raw, norm], capture_output=True)
    v2 = verify(b['dump'], norm, norm + '.verify.json')
    rec = {'board': name, 'before_errors': len(errs), 'before_failed': len(v.get('failed') or []),
           'after_errors': len(v2.get('errors') or []),
           'after_failed': len(v2.get('failed') or []), 'sec': round(time.time() - t0)}
    ok = rec['after_errors'] == 0 and rec['after_failed'] <= rec['before_failed']
    rec['result'] = 'fixed' if ok else 'kept-old'
    if ok:
        import shutil
        shutil.copy2(pf, pf + '.bak_ripfix_' + time.strftime('%Y%m%d_%H%M%S'))
        shutil.copy2(norm, pf)
        shutil.copy2(norm + '.verify.json', pf + '.verify.json')
    json.dump(rec, open(os.path.join(RES, name + '.result.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print(json.dumps(rec, ensure_ascii=False), flush=True)
    return rec


def main():
    os.makedirs(RES, exist_ok=True)
    if sys.argv[1:2] == ['--one']:
        one(sys.argv[2], int(sys.argv[3]))
        return
    n = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 4
    tsec = int(sys.argv[sys.argv.index('--time') + 1]) if '--time' in sys.argv else 1800
    man = json.load(open('work/campaign_manifest.json', encoding='utf-8'))
    todo = []
    only = None
    if '--boards' in sys.argv:
        only = {x.strip() for x in sys.argv[sys.argv.index('--boards') + 1].split(',')}
    for b in man:
        name = b['pcb_name']
        if only and name not in only:
            continue
        if name == 'B05A-2_POOL1_PCB':
            continue
        pf = os.path.join(b['outdir'], 'plan_final.json')
        if not os.path.exists(pf) or not os.path.exists(os.path.join(b['outdir'], 'plan_final_verify.json')):
            continue
        try:
            if not (jl(os.path.join(b['outdir'], 'plan_final_verify.json')).get('errors') or []):
                continue
        except Exception:
            continue
        if os.path.exists(os.path.join(RES, name + '.result.json')):
            continue
        todo.append(name)
    print(f'boards to fix: {len(todo)} {todo}', flush=True)
    running = {}
    while todo or running:
        for k, (p, fo) in list(running.items()):
            if p.poll() is not None:
                fo.close(); running.pop(k)
                print(f'[{time.strftime("%H:%M")}] done {k}', flush=True)
        while len(running) < n and todo:
            nm = todo.pop(0)
            fo = open(os.path.join(RES, nm + '.stdout'), 'w', encoding='utf-8')
            p = subprocess.Popen([sys.executable, '-u', os.path.abspath(__file__), '--one',
                                 nm, str(tsec)], stdout=fo, stderr=subprocess.STDOUT)
            running[nm] = (p, fo)
            print(f'[{time.strftime("%H:%M")}] start {nm}', flush=True)
        time.sleep(10)


if __name__ == '__main__':
    main()
