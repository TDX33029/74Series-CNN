#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Keep work/apply_queue.py running until every landable board has a marker.

A single apply_queue process writes boards one at a time; if it dies (connector
drop, EDA restart) nothing would resume it overnight.  This supervisor checks
every 5 minutes whether an apply_queue is running and, if not, whether any board
still has a 0-error verify and no applied_ok.json; it then starts the queue
again.  It never starts a second writer.

usage: apply_super.py [max_restarts]
"""
import json, os, subprocess, sys, time

PY = sys.executable


def procs():
    ps = subprocess.run(['powershell', '-NoProfile', '-Command',
                         "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\" | "
                         "ForEach-Object { $_.CommandLine }"],
                        capture_output=True, text=True, encoding='utf-8',
                        errors='replace', timeout=60).stdout or ''
    return ps


def pending():
    man = json.load(open('work/campaign_manifest.json', encoding='utf-8'))
    out = []
    for b in man:
        d = b['outdir']
        if not os.path.exists(os.path.join(d, 'plan_final.json')):
            continue
        if os.path.exists(os.path.join(d, 'applied_ok.json')):
            continue
        v = os.path.join(d, 'plan_final_verify.json')
        if not os.path.exists(v):
            continue
        try:
            if json.load(open(v, encoding='utf-8')).get('errors'):
                continue
        except Exception:
            continue
        out.append(b['pcb_name'])
    return out


def main():
    max_restarts = int(sys.argv[1]) if len(sys.argv) > 1 else 20
    log = open('work/apply_super.log', 'a', encoding='utf-8')

    def say(s):
        log.write(f'[{time.strftime("%H:%M:%S")}] {s}\n')
        log.flush()
        print(f'[{time.strftime("%H:%M:%S")}] {s}', flush=True)

    restarts = 0
    say('supervisor up')
    while True:
        time.sleep(300)
        try:
            p = procs()
            if 'apply_queue.py' in p:
                continue
            todo = pending()
            if not todo:
                say('all landable boards applied -> supervisor exits')
                return 0
            if restarts >= max_restarts:
                say(f'giving up after {restarts} restarts, {len(todo)} boards left')
                return 1
            restarts += 1
            say(f'queue down, {len(todo)} boards left -> restart #{restarts}')
            fh = open('work/apply_queue.log', 'a', encoding='utf-8')
            subprocess.Popen([PY, '-u', 'work/apply_queue.py', 'work/campaign_manifest.json'],
                             stdout=fh, stderr=subprocess.STDOUT)
        except Exception as e:
            say(f'cycle error: {e}')


if __name__ == '__main__':
    sys.exit(main())
