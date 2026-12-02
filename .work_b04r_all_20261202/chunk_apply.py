#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Chunked serial plan-apply.

plan-apply with ~1000 tracks in one call makes the EDA bridge hang, so the plan
is split into net chunks and applied one CLI call at a time.  Each call is
bounded and checkpointed.
"""
import json, os, subprocess, sys, time, collections

BASE = '.work_b04r_all_20261202'
PROJ = 'f915e75a7ef6476a9362d994bfcd2727'
WIN = '47dac6ec-d1fb-494b-b2ca-d0904447b2e0'
LAP = '0=1,1=2,2=15,3=16,4=17,5=18'
BOARDS = json.load(open(os.path.join(BASE, 'boards.json'), encoding='utf-8'))
CHUNK = 50


def run(args, out=None, timeout=900):
    env = dict(os.environ, MSYS_NO_PATHCONV='1')
    t0 = time.time()
    try:
        r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', env=env, timeout=timeout)
        rc, so, se = r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired as e:
        rc, so, se = 124, (e.stdout or ''), 'TIMEOUT'
    dt = time.time() - t0
    txt = so + ('\n' + se if se and se.strip() else '')
    if out:
        open(os.path.join(BASE, out), 'w', encoding='utf-8').write(txt)
    return rc, txt, dt


def jload_first(path):
    s = open(os.path.join(BASE, path), encoding='utf-8').read()
    i = s.find('{')
    if i < 0:
        raise ValueError('no json')
    return json.JSONDecoder().raw_decode(s[i:])[0]


def apply_board(i, plan_name):
    name = f'B04R_CONV1-{i}'
    pcb = BOARDS[name]['pcb']
    plan = json.load(open(os.path.join(BASE, plan_name), encoding='utf-8'))
    common = ['--project-uuid', PROJ, '--doc', pcb, '--project', PROJ,
              '--window', WIN, '--layer-map', LAP]
    rec = {'pcb': pcb, 'plan': plan_name, 'nets': len(plan), 'chunks': []}
    print(f'=== {name} {pcb} {plan_name} nets={len(plan)}', flush=True)
    rc, so, dt = run(['doc', 'open', pcb, '--project', PROJ, '--window', WIN])
    print(f'  open rc={rc} {dt:.1f}s', flush=True)
    if rc != 0:
        rec['error'] = 'open failed: ' + so[-300:]
        return rec
    chunks = [plan[k:k + CHUNK] for k in range(0, len(plan), CHUNK)]
    for ci, ch in enumerate(chunks):
        cp = os.path.join(BASE, f'b{i}_chunk{ci:02d}.json')
        json.dump(ch, open(cp, 'w', encoding='utf-8'))
        tag = f'b{i}_chunk{ci:02d}'
        ok = False
        for attempt in range(2):
            rc, so, dt = run(['pcb', 'plan-apply', '--plan', cp] + common +
                             ['--passes', '2'], out=tag + '_apply.json')
            info = {'chunk': ci, 'nets': len(ch), 'rc': rc, 't': round(dt, 1)}
            print(f'  chunk {ci}/{len(chunks)-1} rc={rc} {dt:.1f}s', flush=True)
            if rc == 0:
                try:
                    a = jload_first(tag + '_apply.json')
                    info.update({k: a.get(k) for k in
                                 ('ok', 'reconciled', 'linesCreated', 'viasCreated',
                                  'otherNetsIntact', 'passes')})
                    ok = bool(a.get('ok'))
                except Exception as e:
                    info['parse'] = str(e)
            else:
                info['tail'] = so[-300:]
            rec['chunks'].append(info)
            print('   ', info, flush=True)
            if ok:
                break
            # retry after waiting (bridge may be busy)
            time.sleep(5)
        if not ok:
            rec['error'] = f'chunk {ci} failed'
            return rec
    def retry(cmd, out, timeout=900, n=3):
        for k in range(n):
            rc, so, dt = run(cmd + common[:6], out=out, timeout=timeout)
            if rc == 0:
                return rc, so, dt
            time.sleep(30)
        return rc, so, dt
    time.sleep(20)
    retry(['pcb', 'save'], f'b{i}_save2.txt')
    retry(['doc', 'reload'], f'b{i}_reload2.txt', timeout=600)
    retry(['pcb', 'track-list'], f'b{i}_tracks2.json', timeout=600)
    retry(['pcb', 'via-list'], f'b{i}_vias2.json', timeout=600)
    try:
        rec['tracks'] = jload_first(f'b{i}_tracks2.json')['result']['count']
        rec['vias'] = jload_first(f'b{i}_vias2.json')['result']['count']
    except Exception as e:
        rec['tracks'] = rec['vias'] = f'parse error {e}'
    print('  tracks/vias:', rec['tracks'], rec['vias'], flush=True)
    rc, so, dt = run(['pcb', 'drc'] + common[:6], out=f'b{i}_drc2.json', timeout=2400)
    print(f'  drc rc={rc} {dt:.1f}s', flush=True)
    try:
        dd = jload_first(f'b{i}_drc2.json')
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
    return rec


def main():
    mapping = {1: 'plan_b1_norm.json', 2: 'plan_b2_final4.json', 3: 'plan_b3_norm.json',
               4: 'plan_b4_clean.json', 5: 'plan_b5_clean.json',
               6: 'plan_b6_norm.json', 7: 'plan_b7_norm.json', 8: 'plan_b8_norm.json',
               9: 'plan_b9_norm.json', 10: 'plan_b10_v12.json', 11: 'plan_b11_norm.json'}
    only = [int(x) for x in sys.argv[1:]] or [1]
    summary = {}
    sp = os.path.join(BASE, 'chunk_apply_summary.json')
    if os.path.exists(sp):
        try:
            summary = json.load(open(sp, encoding='utf-8'))
        except Exception:
            summary = {}
    for i in only:
        summary[str(i)] = apply_board(i, mapping[i])
        json.dump(summary, open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(summary, ensure_ascii=False, indent=1))


if __name__ == '__main__':
    main()
