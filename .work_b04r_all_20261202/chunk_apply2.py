#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Crash-tolerant chunked plan-apply: apply a net chunk, save, verify vias.

usage: chunk_apply2.py <board_no> <plan.json> [chunk_size]
"""
import json, os, subprocess, sys, time, collections

BASE = '.work_b04r_all_20261202'
PROJ = 'f915e75a7ef6476a9362d994bfcd2727'
WIN = 'b016691a-7f73-4ed1-bf58-72d05e10ddb7'
LAP = '0=1,1=2,2=15,3=16,4=17,5=18'
BOARDS = json.load(open(os.path.join(BASE, 'boards.json'), encoding='utf-8'))
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def run(args, out=None, timeout=900):
    t0 = time.time()
    try:
        r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
        rc, so, se = r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired as e:
        rc, so, se = 124, (e.stdout or ''), 'TIMEOUT'
    txt = so + ('\n' + se if se and se.strip() else '')
    if out:
        open(os.path.join(BASE, out), 'w', encoding='utf-8').write(txt)
    return rc, txt, time.time() - t0


def jl(path):
    s = open(os.path.join(BASE, path), encoding='utf-8').read()
    i = s.find('{')
    return json.JSONDecoder().raw_decode(s[i:])[0]


def main():
    i = int(sys.argv[1])
    plan_name = sys.argv[2]
    CHUNK = int(sys.argv[3]) if len(sys.argv) > 3 else 25
    pcb = BOARDS[f'B04R_CONV1-{i}']['pcb']
    plan = json.load(open(os.path.join(BASE, plan_name), encoding='utf-8'))
    live = [e for e in plan if not e.get('failed') and e.get('lines')]
    log = lambda s: print(s, flush=True)
    log(f'=== b{i} {pcb} {plan_name} routable nets={len(live)} chunk={CHUNK}')
    rc, so, dt = run(['doc', 'open', pcb, '--project', PROJ, '--window', WIN])
    if rc != 0:
        log('open failed ' + so[-200:])
        return 1
    base = ['--project-uuid', PROJ, '--doc', pcb, '--project', PROJ, '--window', WIN,
            '--layer-map', LAP]
    common = ['--doc', pcb, '--project', PROJ, '--window', WIN]
    chunks = [live[k:k + CHUNK] for k in range(0, len(live), CHUNK)]
    for ci, ch in enumerate(chunks):
        tag = f'b{i}c2_{ci:02d}'
        cp = os.path.join(BASE, tag + '.json')
        json.dump(ch, open(cp, 'w', encoding='utf-8'))
        ok = False
        for attempt in range(3):
            rc, so, dt = run(['pcb', 'plan-apply', '--plan', cp] + base + ['--passes', '2'],
                             out=tag + '_apply.json')
            log(f'  chunk {ci}/{len(chunks)-1} nets={len(ch)} try{attempt} rc={rc} {dt:.0f}s')
            if rc == 0:
                try:
                    a = jl(tag + '_apply.json')
                    log('   ' + str({k: a.get(k) for k in ('ok', 'reconciled', 'linesCreated',
                                                          'viasCreated')}))
                    ok = bool(a.get('ok'))
                except Exception as e:
                    log('   parse ' + str(e))
            else:
                log('   tail ' + so[-160:].replace('\n', ' '))
            if ok:
                break
            time.sleep(10)
        if not ok:
            log('  chunk failed, stop')
            return 2
        # checkpoint save after every chunk
        s_ok = False
        for attempt in range(3):
            rc, so, dt = run(['pcb', 'save'] + common, out=tag + '_save.txt')
            log(f'   save try{attempt} rc={rc} {dt:.0f}s')
            if rc == 0:
                s_ok = True
                break
            time.sleep(15)
        for attempt in range(3):
            rc, so, dt = run(['pcb', 'via-list'] + common, out=tag + '_vias.json', timeout=600)
            if rc == 0:
                try:
                    log('   live vias=' + str(jl(tag + '_vias.json')['result']['count']))
                except Exception:
                    pass
                break
            time.sleep(10)
        if not s_ok:
            log('  save failed after chunk, stop')
            return 3
    log('all chunks applied + saved')
    return 0


if __name__ == '__main__':
    sys.exit(main())
