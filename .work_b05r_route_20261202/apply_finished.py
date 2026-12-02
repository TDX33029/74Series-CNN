#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Serial applier: for every board with a verified plan_final, apply to EDA once.

usage: apply_finished.py <window> [--chunk 15] [--max-boards N]
Skips boards that already have apply_apply_summary.json with tracks>0.
"""
import json, os, subprocess, sys, glob, time

BASE = '.work_b05r_route_20261202'
MAN = json.load(open(os.path.join(BASE, 'boards_manifest.json'), encoding='utf-8'))


def run_one(win, b, chunk):
    outdir = b['outdir']
    plan = os.path.join(outdir, 'plan_final.json')
    tag = os.path.join(outdir, 'apply')
    summ = tag + '_apply_summary.json'
    if os.path.exists(summ):
        try:
            d = json.load(open(summ, encoding='utf-8'))
            if isinstance(d.get('tracks'), int) and d['tracks'] > 0:
                return 'skip'
        except Exception:
            pass
    if not os.path.exists(plan):
        return 'no-plan'
    cmd = [sys.executable, '-u', os.path.join(BASE, 'apply_plan.py'), win,
           b['project_uuid'], b['pcb'], plan, str(chunk), tag]
    env = dict(os.environ, MSYS_NO_PATHCONV='1')
    t0 = time.time()
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', env=env)
    dt = time.time() - t0
    tail = '\n'.join((r.stdout or '').strip().splitlines()[-6:])
    print(f'[{b["pcb_name"]}] rc={r.returncode} {dt:.0f}s\n{tail}\n', flush=True)
    return 'applied' if r.returncode == 0 else 'failed'


def main():
    win = sys.argv[1]
    chunk = 15
    maxb = 99
    for i, a in enumerate(sys.argv):
        if a == '--chunk':
            chunk = int(sys.argv[i + 1])
        if a == '--max-boards':
            maxb = int(sys.argv[i + 1])
    done = 0
    for b in MAN:
        if done >= maxb:
            break
        # chunk: smaller for big boards
        try:
            plan = json.load(open(os.path.join(b['outdir'], 'plan_final.json'), encoding='utf-8'))
            n = len(plan)
        except Exception:
            n = 0
        ch = 20 if n <= 100 else chunk
        st = run_one(win, b, ch)
        print(f'  -> {b["group"]} {b["pcb_name"]}: {st}', flush=True)
        if st in ('applied', 'failed'):
            done += 1
    print('APPLYFINISHED', flush=True)


if __name__ == '__main__':
    main()
