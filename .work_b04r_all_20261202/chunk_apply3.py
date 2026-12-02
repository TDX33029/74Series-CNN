#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Chunked plan-apply with save+reload preamble and per-net bisect fallback.

usage: chunk_apply3.py <board_no> <plan.json> [chunk_size]
"""
import json, os, subprocess, sys, time

BASE = '.work_b04r_all_20261202'
PROJ = 'f915e75a7ef6476a9362d994bfcd2727'
WIN = 'b016691a-7f73-4ed1-bf58-72d05e10ddb7'
LAP = '0=1,1=2,2=15,3=16,4=17,5=18'
BOARDS = json.load(open(os.path.join(BASE, 'boards.json'), encoding='utf-8'))
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
LOG = []


def log(s):
    print(s, flush=True)
    LOG.append(s)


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
    plan = [e for e in json.load(open(os.path.join(BASE, plan_name), encoding='utf-8'))
            if not e.get('failed') and e.get('lines')]
    common = ['--doc', pcb, '--project', PROJ, '--window', WIN]
    base = ['--project-uuid', PROJ] + common + ['--layer-map', LAP]
    log(f'=== b{i} {pcb} {plan_name} nets={len(plan)} chunk={CHUNK}')
    rc, so, dt = run(['doc', 'open', pcb, '--project', PROJ, '--window', WIN])
    if rc != 0:
        log('open failed ' + so[-200:])
        return 1

    def save_reload(tag):
        for k in range(3):
            rc, _, dt = run(['pcb', 'save'] + common, out=tag + '_save.txt')
            if rc == 0:
                break
            time.sleep(15)
        for k in range(3):
            rc, _, dt = run(['doc', 'reload'] + common, out=tag + '_reload.txt', timeout=600)
            if rc == 0:
                return True
            time.sleep(15)
        return False

    def apply(nets, tag):
        cp = os.path.join(BASE, tag + '.json')
        json.dump(nets, open(cp, 'w', encoding='utf-8'))
        for attempt in range(3):
            rc, so, dt = run(['pcb', 'plan-apply', '--plan', cp] + base + ['--passes', '2'],
                             out=tag + '_apply.json', timeout=1200)
            if rc == 0:
                try:
                    a = jl(tag + '_apply.json')
                    log(f'   {tag} ok={a.get("ok")} lines={a.get("linesCreated")} '
                        f'vias={a.get("viasCreated")} {dt:.0f}s')
                    return bool(a.get('ok')), a
                except Exception as e:
                    log(f'   {tag} parse {e}')
            else:
                log(f'   {tag} rc={rc} {dt:.0f}s ' + so[-140:].replace('\n', ' '))
            time.sleep(10)
        return False, None

    save_reload(f'b{i}c3_pre')
    log('  preamble save+reload done')
    chunks = [plan[k:k + CHUNK] for k in range(0, len(plan), CHUNK)]
    bad = []
    for ci, ch in enumerate(chunks):
        tag = f'b{i}c3_{ci:02d}'
        ok, a = apply(ch, tag)
        if not ok:
            log(f'  chunk {ci} failed -> bisect')
            queue = [ch]
            while queue:
                sub = queue.pop(0)
                if len(sub) == 1:
                    bad.append(sub[0])
                    log('   UNROUTABLE-IN-EDA: ' + sub[0]['net'])
                    continue
                mid = len(sub) // 2
                ok1, _ = apply(sub[:mid], tag + f'_a{len(queue)}')
                if not ok1:
                    queue.append(sub[:mid])
                ok2, _ = apply(sub[mid:], tag + f'_b{len(queue)}')
                if not ok2:
                    queue.append(sub[mid:])
        if not save_reload(tag):
            log('  save/reload failed, stop')
            return 3
        rc, _, dt = run(['pcb', 'via-list'] + common, out=tag + '_vias.json', timeout=600)
        try:
            log('   live vias=' + str(jl(tag + '_vias.json')['result']['count']))
        except Exception:
            pass
    log('done; failed nets: ' + json.dumps([e['net'] for e in bad], ensure_ascii=False))
    json.dump([e['net'] for e in bad], open(os.path.join(BASE, f'b{i}_eda_bad.json'), 'w'))
    return 0


if __name__ == '__main__':
    sys.exit(main())
