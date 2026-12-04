#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Give a board's still-failing nets first choice on an empty board.

A seeded repair rarely helps: the copper is already dense, so a blocked net
stays blocked.  Routing the failed nets FIRST (router --first) lets them pick
their lanes before everything else, then the remaining nets route around them.
The result is only kept when it has fewer failed nets and 0 clearance errors.

usage: first_once.py <manifest.json> [N] [--time SEC] [--boards a,b]
       first_once.py --one <manifest.json> <pcb_name> <sec>
"""
import json, os, subprocess, sys, time

ROUTER = '.work_b04r_route_20261202/scripts/router_neg18.py'
VERIFY = '.work_b04r_route_20261202/scripts/verify_plan.py'
NORM = '.work_b04r_all_20261202/normalize_plan.py'
RES = os.environ.get('FIRST_RES', 'work/first')
ENV = dict(os.environ, MSYS_NO_PATHCONV='1', ROUTE_W='2.0', ROUTE_STEP='11',
           ROUTE_ITER_EXPAND='3000000,8000000,8000000', ROUTE_MAX_EXPAND='8000000')


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def verdict(dump, plan, out):
    subprocess.run([sys.executable, VERIFY, '--dump', dump, '--plan', plan, '--out', out],
                   capture_output=True, timeout=7200)
    v = jl(out)
    try:
        pl = jl(plan)
        bad = sum(1 for e in pl if e.get('failed') or not e.get('lines'))
    except Exception:
        bad = None
    return len(v.get('errors') or []), bad


def one(man_path, name, sec):
    man = json.load(open(man_path, encoding='utf-8'))
    b = next(x for x in man if x['pcb_name'] == name)
    pf = os.path.join(b['outdir'], 'plan_final.json')
    plan = jl(pf)
    failed = [e['net'] for e in plan if e.get('failed') or not e.get('lines')]
    if not failed:
        return {'board': name, 'result': 'already-complete'}
    fp = os.path.join(RES, name + '.first.json')
    json.dump(failed, open(fp, 'w', encoding='utf-8'), ensure_ascii=False)
    raw = os.path.join(RES, name + '.raw.json')
    log = os.path.join(RES, name + '.log')
    t0 = time.time()
    with open(log, 'w', encoding='utf-8') as fh:
        fh.write(f'--- first-pass on {len(failed)} failed nets\n')
        fh.flush()
        subprocess.run([sys.executable, '-u', ROUTER, '--model', b['dump'], '--out', raw,
                        '--report', os.path.join(RES, name + '.report.json'),
                        '--first', fp, '--iters', '4', '--time', str(sec),
                        '--rip-max', '8'], stdout=fh, stderr=subprocess.STDOUT, env=ENV)
    if not os.path.exists(raw):
        return {'board': name, 'result': 'router-failed'}
    norm = os.path.join(RES, name + '.plan.json')
    subprocess.run([sys.executable, NORM, raw, norm], capture_output=True)
    e_new, f_new = verdict(b['dump'], norm, norm + '.verify.json')
    e_old, f_old = verdict(b['dump'], pf, os.path.join(RES, name + '.old_verify.json'))
    rec = {'board': name, 'failed_before': f_old, 'failed_after': f_new,
           'errors_after': e_new, 'sec': round(time.time() - t0)}

    def install(src, src_verify, tag):
        import shutil
        shutil.copy2(pf, pf + '.bak_first_' + time.strftime('%Y%m%d_%H%M%S'))
        shutil.copy2(src, pf)
        # apply_queue looks for plan_final_verify.json or plan_final.json.verify.json
        shutil.copy2(src_verify, os.path.join(b['outdir'], 'plan_final_verify.json'))
        shutil.copy2(src_verify, pf + '.verify.json')
        rec['result'] = tag

    if e_new == 0 and f_new is not None and f_old is not None and f_new < f_old:
        install(norm, norm + '.verify.json', 'accepted')
    elif (f_new is not None and f_old is not None and f_new < f_old
          and 0 < e_new <= 4):
        # B08A-6: the fresh route put all 215 nets down with a single 5.9 mil
        # via-track slip, and requiring errors==0 threw the whole plan away in
        # favour of one with 12 unrouted nets.  Rip just the guilty nets and
        # retry with the true-rule inflation before deciding.
        try:
            sys.path.insert(0, 'work')
            import fix_clearance as FC
            nets = []
            for e in (jl(norm + '.verify.json').get('errors') or []):
                n0 = e.split(':')[0].strip()
                if n0 and n0 not in nets:
                    nets.append(n0)
            fixed = None
            for tag, pad, trk, vt in (('tight', 12, 10.6, 21.5),
                                      ('loose', 10, 10.5, 22.0)):
                got = FC.attempt(b, norm, nets, 'first' + tag, pad, trk, vt)
                if got and got[0] == 0:
                    fixed = got[2]
                    break
            if fixed:
                install(fixed, fixed + '.verify.json', 'accepted-after-repair')
            else:
                rec['result'] = 'kept-old (new plan %d clearance errors, repair failed)' % e_new
        except Exception as ex:
            rec['result'] = 'kept-old (repair error: %s)' % ex
    else:
        rec['result'] = 'kept-old'
    json.dump(rec, open(os.path.join(RES, name + '.result.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    print(json.dumps(rec, ensure_ascii=False), flush=True)
    return rec


def main():
    os.makedirs(RES, exist_ok=True)
    if sys.argv[1:2] == ['--one']:
        one(sys.argv[2], sys.argv[3], int(sys.argv[4]))
        return
    man_path = sys.argv[1]
    n = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 6
    tsec = int(sys.argv[sys.argv.index('--time') + 1]) if '--time' in sys.argv else 3000
    only = None
    if '--boards' in sys.argv:
        only = {x.strip() for x in sys.argv[sys.argv.index('--boards') + 1].split(',')}
    man = json.load(open(man_path, encoding='utf-8'))
    todo = []
    for b in man:
        name = b['pcb_name']
        if only and name not in only:
            continue
        if not os.path.exists(os.path.join(b['outdir'], 'plan_final.json')):
            continue
        if os.path.exists(os.path.join(RES, name + '.result.json')):
            continue
        todo.append(name)
    print(f'boards: {len(todo)}', flush=True)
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
                                  os.path.abspath(man_path), nm, str(tsec)],
                                 stdout=fo, stderr=subprocess.STDOUT)
            running[nm] = (p, fo)
            print(f'[{time.strftime("%H:%M")}] start {nm}', flush=True)
        time.sleep(10)


if __name__ == '__main__':
    main()
