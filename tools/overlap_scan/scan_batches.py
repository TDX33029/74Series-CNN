#!/usr/bin/env python3
"""分批扫描驱动：每批 N 块板，读取前重启 EasyEDA 并重开工程，规避渲染器内存崩溃。

用法:
    python -I tools/overlap_scan/scan_batches.py [--batch 8] [--sleep 0.6]
"""
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.abspath(os.path.join(HERE, '..', '..'))
PROJECT = '74CNN-BRD'
PROJ_UUID = '86c1d8c59be2462ebb49fab075a5c297'
EXE = 'easyeda'
DONE = {'B01', 'B02', 'B13', 'PCB101', 'PCB102', 'PCB107', 'PCB108',
        'PCB109', 'PCB11', 'PCB110', 'PCB111', 'PCB112', 'PCB113'}


def run(args, timeout=300):
    return subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                          encoding='utf-8', errors='replace', timeout=timeout,
                          cwd=ROOT)


def ps(cmd):
    return subprocess.run(['powershell', '-NoProfile', '-Command', cmd],
                          capture_output=True, text=True)


def health_window(timeout=120):
    t0 = time.time()
    while time.time() - t0 < timeout:
        r = run(['health'], timeout=30)
        try:
            d = json.loads(r.stdout)
            ws = d.get('found', {}).get('raw', {}).get('windows', [])
            if ws:
                return ws[0]['windowId']
        except Exception:
            pass
        time.sleep(3)
    return None


def restart_and_open():
    ps("Get-Process lceda-pro -ErrorAction SilentlyContinue | Stop-Process -Force")
    time.sleep(3)
    ps("Start-Process -FilePath 'C:\\Program Files\\lceda-pro\\lceda-pro.exe'")
    wid = health_window()
    if not wid:
        return None
    r = run(['project', 'open', '--project-uuid', PROJ_UUID, '--window', wid,
             '--allow-discard-unsaved'], timeout=180)
    return wid if '"opened": true' in r.stdout else None


def all_boards():
    r = run(['call', 'pcb.documents.list', '--project', PROJECT])
    d = json.loads(r.stdout)
    return sorted(p['name'] for p in d['result']['pcbs'])


def main():
    batch = 8
    sleep_s = 0.6
    a = sys.argv[1:]
    if '--batch' in a:
        batch = int(a[a.index('--batch') + 1])
    if '--sleep' in a:
        sleep_s = float(a[a.index('--sleep') + 1])
    boards = [b for b in all_boards() if b not in DONE]
    print('remaining:', len(boards), boards, flush=True)
    for i in range(0, len(boards), batch):
        chunk = boards[i:i + batch]
        wid = restart_and_open()
        if not wid:
            print(f'[BATCH] restart/open failed for {chunk}', flush=True)
            continue
        print(f'[BATCH] app ready {wid} -> {",".join(chunk)}', flush=True)
        r = subprocess.run([sys.executable, '-I',
                            os.path.join(HERE, 'scan_v2.py'),
                            '--boards', ','.join(chunk),
                            '--sleep', str(sleep_s)],
                           capture_output=True, text=True, encoding='utf-8',
                           errors='replace', timeout=1200, cwd=ROOT)
        print(r.stdout[-3000:], flush=True)
        if r.returncode != 0:
            print('scan rc', r.returncode, r.stderr[-500:], flush=True)


if __name__ == '__main__':
    main()
