#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Parallel offline router driver (EDA never touched).

Robust replacement for campaign_sched.py: liveness is checked with `tasklist`
against a per-board PID lock file, so a scheduler restart neither double-routes
a board nor stalls when a PowerShell probe hangs.

usage: campaign_sched2.py <manifest.json> [N] [--time SEC]
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def pid_alive(pid):
    try:
        r = subprocess.run(['tasklist', '/FI', f'PID eq {pid}', '/NH'],
                           capture_output=True, text=True, encoding='utf-8', errors='replace', timeout=20)
        return str(pid) in (r.stdout or '')
    except Exception:
        return False


def lock_path(outdir):
    return os.path.join(outdir, 'routing.lock')


def busy(entry):
    p = lock_path(entry['outdir'])
    if not os.path.exists(p):
        return False
    try:
        pid = int(open(p).read().strip())
    except Exception:
        return False
    if pid_alive(pid):
        return True
    os.remove(p)
    return False


def pending(man):
    out = []
    for b in man:
        if os.path.exists(os.path.join(b['outdir'], 'plan_final.json')):
            continue
        if os.path.exists(os.path.join(b['outdir'], 'watchdog_giveup.json')):
            continue
        if not (b['dump'] and os.path.exists(b['dump'])):
            continue
        if busy(b):
            continue
        out.append(b)
    return out


def launch(b, tsec):
    log = os.path.join(BASE, 'out', os.path.basename(b['outdir']) + '.log')
    fh = open(log, 'a', encoding='utf-8')
    fh.write(f'\n--- campaign launch {time.strftime("%H:%M:%S")} budget={tsec}\n')
    fh.flush()
    p = subprocess.Popen(
        [sys.executable, '-u', os.path.join(BASE, 'route_board.py'),
         b['dump'], b['outdir'], '--step', '10', '--time', str(tsec), '--rounds', '2'],
        stdout=fh, stderr=subprocess.STDOUT, env=ENV)
    open(lock_path(b['outdir']), 'w').write(str(p.pid))
    return p


def main():
    man = json.load(open(sys.argv[1], encoding='utf-8'))
    n = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 4
    tsec = 3000
    for i, a in enumerate(sys.argv):
        if a == '--time':
            tsec = int(sys.argv[i + 1])
    running = {}
    last_note = 0
    while True:
        for name, p in list(running.items()):
            if p.poll() is not None:
                print(f'[{time.strftime("%H:%M")}] done {name} rc={p.returncode}', flush=True)
                running.pop(name)
        pend = pending(man)            # excludes boards with a live lock
        alive = sum(1 for b in man if busy(b))
        while alive < n and pend:
            b = pend.pop(0)
            key = os.path.basename(b['outdir'])
            if key in running:
                continue
            running[key] = launch(b, tsec)
            alive += 1
            print(f'[{time.strftime("%H:%M")}] start {key}', flush=True)
        if not pend and not running:
            print('CAMPAIGNDONE', flush=True)
            break
        if time.time() - last_note > 300:
            last_note = time.time()
            print(f'[{time.strftime("%H:%M")}] status: running={len(running)} '
                  f'alive_locks={alive} pending={len(pend)}', flush=True)
        time.sleep(15)


if __name__ == '__main__':
    main()
