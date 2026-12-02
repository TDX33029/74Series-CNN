#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Save + reload + read counts + DRC for an applied board (no plan writes)."""
import json, os, subprocess, sys, time, collections

BASE = '.work_b04r_all_20261202'
PROJ = 'f915e75a7ef6476a9362d994bfcd2727'
WIN = 'b016691a-7f73-4ed1-bf58-72d05e10ddb7'
BOARDS = json.load(open(os.path.join(BASE, 'boards.json'), encoding='utf-8'))


def run(args, out=None, timeout=900):
    env = dict(os.environ, MSYS_NO_PATHCONV='1')
    t0 = time.time()
    try:
        r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', env=env, timeout=timeout)
        rc, so, se = r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired as e:
        rc, so, se = 124, (e.stdout or b'').decode('utf-8', 'replace') if isinstance(e.stdout, bytes) else (e.stdout or ''), 'TIMEOUT'
    txt = so + ('\n' + se if se and se.strip() else '')
    if out:
        open(os.path.join(BASE, out), 'w', encoding='utf-8').write(txt)
    return rc, txt, time.time() - t0


def jload(path):
    s = open(os.path.join(BASE, path), encoding='utf-8').read()
    i = s.find('{')
    if i < 0:
        raise ValueError('no json in ' + path)
    return json.JSONDecoder().raw_decode(s[i:])[0]


def retry(args, out, timeout=900, n=3):
    for k in range(n):
        rc, so, dt = run(args, out=out, timeout=timeout)
        if rc == 0:
            return rc, so, dt
        time.sleep(20)
    return rc, so, dt


def finalize(i, delta=None):
    name = f'B04R_CONV1-{i}'
    pcb = BOARDS[name]['pcb']
    common = ['--doc', pcb, '--project', PROJ, '--window', WIN]
    rec = {'pcb': pcb}
    print(f'=== {name} {pcb}', flush=True)
    rc, so, dt = run(['doc', 'open', pcb, '--project', PROJ, '--window', WIN])
    print(f'  open rc={rc} {dt:.1f}s', flush=True)
    if rc != 0:
        rec['error'] = so[-300:]
        return rec
    if delta:
        rc, so, dt = retry(['pcb', 'plan-apply', '--plan', delta,
                            '--project-uuid', PROJ, '--doc', pcb, '--project', PROJ,
                            '--window', WIN, '--layer-map', '0=1,1=2,2=15,3=16,4=17,5=18',
                            '--passes', '2'], out=f'b{i}_delta_apply.json')
        print(f'  delta rc={rc} {dt:.1f}s', flush=True)
        rec['delta_rc'] = rc
    rc, so, dt = retry(['pcb', 'save'] + common, out=f'b{i}_save3.txt')
    print(f'  save rc={rc} {dt:.1f}s', flush=True)
    rec['save_rc'] = rc
    rc, so, dt = retry(['doc', 'reload'] + common, out=f'b{i}_reload3.txt', timeout=600)
    print(f'  reload rc={rc} {dt:.1f}s', flush=True)
    rc, so, dt = retry(['pcb', 'track-list'] + common, out=f'b{i}_tracks3.json', timeout=600)
    rc2, so2, dt2 = retry(['pcb', 'via-list'] + common, out=f'b{i}_vias3.json', timeout=600)
    try:
        rec['tracks'] = jload(f'b{i}_tracks3.json')['result']['count']
        rec['vias'] = jload(f'b{i}_vias3.json')['result']['count']
    except Exception as e:
        rec['tracks'] = rec['vias'] = f'err {e}'
    print('  tracks/vias', rec['tracks'], rec['vias'], flush=True)
    rc, so, dt = retry(['pcb', 'drc'] + common, out=f'b{i}_drc3.json', timeout=2400)
    print(f'  drc rc={rc} {dt:.1f}s', flush=True)
    try:
        d = jload(f'b{i}_drc3.json')
        c = collections.Counter()
        nets = collections.Counter()

        def walk(n):
            if isinstance(n, dict):
                if isinstance(n.get('errorType'), str):
                    c[n['errorType']] += 1
                    if n['errorType'] == 'Connection Error':
                        nets[n.get('net')] += 1
                for v in n.values():
                    walk(v)
            elif isinstance(n, list):
                for v in n:
                    walk(v)
        walk(d.get('result'))
        rec['drc'] = dict(c)
        rec['drc_nets'] = dict(nets)
    except Exception as e:
        rec['drc'] = f'err {e}'
    print('  drc', rec['drc'], rec.get('drc_nets'), flush=True)
    return rec


if __name__ == '__main__':
    args = sys.argv[1:]
    i = int(args[0])
    delta = args[1] if len(args) > 1 else None
    rec = finalize(i, delta)
    sp = os.path.join(BASE, 'finalize_summary.json')
    data = {}
    if os.path.exists(sp):
        try:
            data = json.load(open(sp, encoding='utf-8'))
        except Exception:
            data = {}
    data[str(i)] = rec
    json.dump(data, open(sp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print(json.dumps(rec, ensure_ascii=False, indent=1))
