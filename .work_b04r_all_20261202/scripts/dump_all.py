#!/usr/bin/env python3
# -*- coding: utf-8 -*-
import json, subprocess, sys, os, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
WIN = '8c0f8a0d-225c-452a-9032-b0bf3367b92f'
PROJ = 'f915e75a7ef6476a9362d994bfcd2727'
BASE = '.work_b04r_all_20261202'
boards = json.load(open(os.path.join(BASE, 'boards.json'), encoding='utf-8'))

def run(args, out=None, timeout=180):
    env = dict(os.environ, MSYS_NO_PATHCONV='1')
    t0 = time.time()
    r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=env, timeout=timeout)
    dt = time.time() - t0
    if out:
        open(out, 'w', encoding='utf-8').write(r.stdout + '\n' + r.stderr)
    return r.returncode, r.stdout, r.stderr, dt

summary = {}
for i in range(1, 12):
    name = f'B04R_CONV1-{i}'
    pcb = boards[name]['pcb']
    print(f'--- {name} {pcb}', flush=True)
    rc, so, se, dt = run(['doc', 'open', pcb, '--project', PROJ, '--window', WIN])
    print(f'  open rc={rc} {dt:.1f}s', flush=True)
    if rc != 0:
        print(so[-400:], se[-400:], flush=True)
        summary[name] = {'error': 'open failed'}
        continue
    rc, so, se, dt = run(['pcb', 'save', '--doc', pcb, '--project', PROJ, '--window', WIN])
    print(f'  save rc={rc} {dt:.1f}s', flush=True)
    run(['doc', 'reload', '--doc', pcb, '--project', PROJ, '--window', WIN])
    rc, so, se, dt = run(['pcb', 'dump', '--doc', pcb, '--project', PROJ, '--window', WIN],
                         out=os.path.join(BASE, f'b{i}_dump.json'))
    print(f'  dump rc={rc} {dt:.1f}s', flush=True)
    run(['pcb', 'track-list', '--doc', pcb, '--project', PROJ, '--window', WIN],
        out=os.path.join(BASE, f'b{i}_tracks.json'))
    run(['pcb', 'via-list', '--doc', pcb, '--project', PROJ, '--window', WIN],
        out=os.path.join(BASE, f'b{i}_vias.json'))
    try:
        d = json.load(open(os.path.join(BASE, f'b{i}_dump.json'), encoding='utf-8'))
        td = json.load(open(os.path.join(BASE, f'b{i}_tracks.json'), encoding='utf-8'))
        vd = json.load(open(os.path.join(BASE, f'b{i}_vias.json'), encoding='utf-8'))
        summary[name] = dict(pcb=pcb, comps=len(d.get('components', [])),
                             copperLayers=d.get('copperLayers'),
                             tracks=td.get('result', {}).get('count'),
                             vias=vd.get('result', {}).get('count'))
    except Exception as e:
        summary[name] = dict(pcb=pcb, error=str(e))
    print('  ', summary[name], flush=True)

json.dump(summary, open(os.path.join(BASE, 'dump_summary.json'), 'w', encoding='utf-8'),
          ensure_ascii=False, indent=1)
print(json.dumps(summary, ensure_ascii=False, indent=1))
