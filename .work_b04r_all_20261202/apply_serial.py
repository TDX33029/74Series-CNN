#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Serial plan-apply for verified boards: open -> dry-run -> apply -> save ->
reload -> count -> DRC.  One board at a time, pinned with --doc."""
import json, os, subprocess, sys, time

BASE = '.work_b04r_all_20261202'
PROJ = 'f915e75a7ef6476a9362d994bfcd2727'
WIN = '47dac6ec-d1fb-494b-b2ca-d0904447b2e0'
LAP = '0=1,1=2,2=15,3=16,4=17,5=18'
BOARDS = json.load(open(os.path.join(BASE, 'boards.json'), encoding='utf-8'))
PLANS = {
    1: 'plan_b1_v12.json',
    6: 'plan_b6_v12.json',
    7: 'plan_b7_v12.json',
    9: 'plan_b9_v12.json',
    11: 'plan_b11_v13b.json',
}

def run(args, out=None, timeout=1800):
    env = dict(os.environ, MSYS_NO_PATHCONV='1')
    t0 = time.time()
    r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=env, timeout=timeout)
    dt = time.time() - t0
    txt = r.stdout + ('\n' + r.stderr if r.stderr.strip() else '')
    if out:
        open(os.path.join(BASE, out), 'w', encoding='utf-8').write(txt)
    return r.returncode, txt, dt

def jload_first(path):
    s = open(os.path.join(BASE, path), encoding='utf-8').read()
    try:
        return json.JSONDecoder().raw_decode(s)[0]
    except Exception:
        # find first '{'
        i = s.find('{')
        return json.JSONDecoder().raw_decode(s[i:])[0]

def main():
    only = [int(x) for x in sys.argv[1:]] or sorted(PLANS)
    summary = {}
    for i in only:
        name = f'B04R_CONV1-{i}'
        pcb = BOARDS[name]['pcb']
        plan = os.path.join(BASE, PLANS[i])
        rec = {'pcb': pcb, 'plan': PLANS[i]}
        print(f'=== {name} {pcb} {PLANS[i]}', flush=True)
        rc, so, dt = run(['doc', 'open', pcb, '--project', PROJ, '--window', WIN])
        print(f'  open rc={rc} {dt:.1f}s', flush=True)
        if rc != 0:
            rec['error'] = 'open failed'
            summary[i] = rec
            continue
        common = ['--project-uuid', PROJ, '--doc', pcb, '--project', PROJ,
                  '--window', WIN, '--layer-map', LAP]
        rc, so, dt = run(['pcb', 'plan-apply', '--plan', plan] + common + ['--dry-run'],
                         out=f'b{i}_dry2.json')
        rec['dry_rc'] = rc
        print(f'  dry rc={rc} {dt:.1f}s', flush=True)
        if rc != 0:
            print(so[-800:], flush=True)
            rec['error'] = 'dry-run failed'
            summary[i] = rec
            continue
        d = jload_first(f'b{i}_dry2.json')
        rec['dry'] = {k: d.get(k) for k in ('ok', 'reconciled', 'linesCreated',
                                            'viasCreated', 'otherNetsIntact')}
        print('  dry:', rec['dry'], flush=True)
        rc, so, dt = run(['pcb', 'plan-apply', '--plan', plan] + common,
                         out=f'b{i}_apply2.json')
        rec['apply_rc'] = rc
        print(f'  apply rc={rc} {dt:.1f}s', flush=True)
        if rc != 0:
            print(so[-800:], flush=True)
            rec['error'] = 'apply failed'
            summary[i] = rec
            continue
        a = jload_first(f'b{i}_apply2.json')
        rec['apply'] = {k: a.get(k) for k in ('ok', 'reconciled', 'linesCreated',
                                              'viasCreated', 'otherNetsIntact',
                                              'passes')}
        print('  apply:', rec['apply'], flush=True)
        run(['pcb', 'save'] + common[:6], out=f'b{i}_save2.txt')
        run(['doc', 'reload'] + common[:6], out=f'b{i}_reload2.txt')
        _, so, _ = run(['pcb', 'track-list'] + common[:6], out=f'b{i}_tracks2.json')
        _, so2, _ = run(['pcb', 'via-list'] + common[:6], out=f'b{i}_vias2.json')
        try:
            rec['tracks'] = jload_first(f'b{i}_tracks2.json')['result']['count']
            rec['vias'] = jload_first(f'b{i}_vias2.json')['result']['count']
        except Exception as e:
            rec['tracks'] = rec['vias'] = f'parse error {e}'
        print('  tracks/vias:', rec['tracks'], rec['vias'], flush=True)
        rc, so, dt = run(['pcb', 'drc'] + common[:6], out=f'b{i}_drc2.json',
                         timeout=2400)
        rec['drc_rc'] = rc
        print(f'  drc rc={rc} {dt:.1f}s', flush=True)
        try:
            dd = jload_first(f'b{i}_drc2.json')
            import collections
            c = collections.Counter()
            def walk(n):
                if isinstance(n, dict):
                    if isinstance(n.get('errorType'), str):
                        c[n['errorType']] += 1
                    for v in n.values():
                        walk(v)
                elif isinstance(n, list):
                    for v in n:
                        walk(v)
            walk(dd.get('result'))
            rec['drc'] = dict(c)
        except Exception as e:
            rec['drc'] = f'parse error {e}'
        print('  drc:', rec['drc'], flush=True)
        summary[i] = rec
        json.dump(summary, open(os.path.join(BASE, 'apply_summary.json'), 'w',
                                encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))

if __name__ == '__main__':
    main()
