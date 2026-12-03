#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Keep N boards routing in parallel until every manifest board has plan_final.

usage: sched.py [N] [--time 1200]
"""
import json, os, subprocess, sys, time

BASE = '.work_b05r_route_20261202'
MAN = json.load(open(os.path.join(BASE, 'boards_manifest.json'), encoding='utf-8'))
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def inflight():
    """outdir basenames of boards already being routed by another process."""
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
        for tok in line.replace(chr(92), '/').split():
            if tok.endswith('.json') and '/out/' not in tok:
                busy.add(os.path.splitext(os.path.basename(tok))[0])
    return busy


def pending():
    out = []
    for b in MAN:
        if not os.path.exists(os.path.join(b['outdir'], 'plan_final.json')):
            # skip boards whose dump is missing
            if b['dump'] and os.path.exists(b['dump']):
                out.append(b)
    return out


def launch(b, tsec):
    log = os.path.join(BASE, 'out', os.path.basename(b['outdir']) + '.log')
    fh = open(log, 'a', encoding='utf-8')
    fh.write(f'\n--- launch {time.strftime("%H:%M:%S")} budget={tsec}\n')
    fh.flush()
    return subprocess.Popen([sys.executable, '-u', os.path.join(BASE, 'route_board.py'),
                             b['dump'], b['outdir'], '--step', '10',
                             '--time', str(tsec), '--rounds', '2'], stdout=fh, stderr=subprocess.STDOUT,
                            env=ENV)


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 4
    tsec = 1200
    for i, a in enumerate(sys.argv):
        if a == '--time':
            tsec = int(sys.argv[i + 1])
    running = {}
    while True:
        busy = inflight()
        pend = [b for b in pending() if b['pcb_name'] + '_' + b['pcb'][:8] not in busy]
        if busy and not running:
            print(f'[{time.strftime("%H:%M")}] external in-flight: {sorted(busy)}', flush=True)
        if not pend and not running:
            print('SCHEDDONE', flush=True)
            break
        # reap
        for name, p in list(running.items()):
            if p.poll() is not None:
                print(f'[{time.strftime("%H:%M")}] done {name} rc={p.returncode}', flush=True)
                running.pop(name)
        while len(running) + len(busy) < n and pend:
            b = pend.pop(0)
            key = os.path.basename(b['outdir'])
            if key in running:
                continue
            running[os.path.basename(b['outdir'])] = launch(b, tsec)
            print(f'[{time.strftime("%H:%M")}] start {os.path.basename(b["outdir"])}', flush=True)
        time.sleep(30)


if __name__ == '__main__':
    main()
