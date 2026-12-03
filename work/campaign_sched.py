#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Route a filtered manifest in parallel (offline only, never touches EDA).

usage: campaign_sched.py <manifest.json> [N] [--time SEC]
Each entry needs {pcb_name, pcb, project_uuid, dump, outdir}; boards that
already have <outdir>/plan_final.json are skipped.
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def inflight():
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-Command',
                            "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\""
                            " | Where-Object { $_.CommandLine -match 'route_board.py' }"
                            " | ForEach-Object { $_.CommandLine }"],
                           capture_output=True, text=True, encoding='utf-8',
                           errors='replace', timeout=120)
        txt = r.stdout or ''
    except Exception:
        return set()
    busy = set()
    for line in txt.splitlines():
        for tok in line.replace('\\', '/').split():
            if tok.endswith('.json') and '/out/' not in tok:
                busy.add(os.path.splitext(os.path.basename(tok))[0])
    return busy


def pending(man):
    out = []
    for b in man:
        if os.path.exists(os.path.join(b['outdir'], 'plan_final.json')):
            continue
        if b['dump'] and os.path.exists(b['dump']):
            out.append(b)
    return out


def launch(b, tsec):
    log = os.path.join(BASE, 'out', os.path.basename(b['outdir']) + '.log')
    fh = open(log, 'a', encoding='utf-8')
    fh.write(f'\n--- campaign launch {time.strftime("%H:%M:%S")} budget={tsec}\n')
    fh.flush()
    return subprocess.Popen(
        [sys.executable, '-u', os.path.join(BASE, 'route_board.py'),
         b['dump'], b['outdir'], '--step', '10', '--time', str(tsec), '--rounds', '2'],
        stdout=fh, stderr=subprocess.STDOUT, env=ENV)


def main():
    man = json.load(open(sys.argv[1], encoding='utf-8'))
    n = int(sys.argv[2]) if len(sys.argv) > 2 and sys.argv[2].isdigit() else 4
    tsec = 3000
    for i, a in enumerate(sys.argv):
        if a == '--time':
            tsec = int(sys.argv[i + 1])
    running = {}
    while True:
        busy = inflight()
        pend = [b for b in pending(man) if b['pcb_name'] + '_' + b['pcb'][:8] not in busy]
        if not pend and not running:
            print('CAMPAIGNDONE', flush=True)
            break
        for name, p in list(running.items()):
            if p.poll() is not None:
                print(f'[{time.strftime("%H:%M")}] done {name} rc={p.returncode}', flush=True)
                running.pop(name)
        while len(running) + len(busy) < n and pend:
            b = pend.pop(0)
            key = os.path.basename(b['outdir'])
            if key in running:
                continue
            running[key] = launch(b, tsec)
            print(f'[{time.strftime("%H:%M")}] start {key}', flush=True)
        time.sleep(30)


if __name__ == '__main__':
    main()
