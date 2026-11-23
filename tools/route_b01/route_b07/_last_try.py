"""Final bounded attempt on the 3 remaining hard nets (one net per call)."""
import json
import os
import subprocess
import time

BASE = r'D:\Document\tempPrj\74Series-CNN'
OUT = os.path.join(BASE, 'tools', 'route_b01', 'route_b07')
EXE = r'C:\Users\Lenovo\.local\bin\easyeda.EXE'
DOC = '000c8f570cc54920'
PROJECT = '74CNN-BRD'
WIN = open(os.path.join(OUT, '_window.txt'), encoding='utf-8').read().strip()
C = ['--doc', DOC, '--project', PROJECT, '--window', WIN]
NETS = ['LEDPWR_A', 'POOL2_OUT_DATA7', 'RESET_N']


def run(a, t=150):
    try:
        p = subprocess.run(a, cwd=BASE, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', timeout=t)
        return p.returncode, (p.stdout or '') + (p.stderr or '')
    except subprocess.TimeoutExpired:
        return -99, 'TIMEOUT'


def parse(s):
    i = s.find('{')
    if i < 0:
        return None
    try:
        o, _ = json.JSONDecoder().raw_decode(s[i:])
        return o
    except Exception:
        return None


for net in NETS:
    args = [EXE, 'pcb', 'autoroute', '--layers', '1,2,15,16,17,18', '--timeout', '90s',
            '--net', net, '--ignore-net', 'GND', '--ignore-net', '+5V', '--ignore-net', '+VLED'] + C
    rc, out = run(args)
    d = parse(out)
    print('NET', net, 'rc=', rc, 'router=', (d or {}).get('router', {}),
          'tail=', out[-200:].replace('\n', ' '), flush=True)
    run([EXE, 'pcb', 'save'] + C, 120)
    run([EXE, 'doc', 'reload', DOC] + C, 180)
    rc2, o2 = run([EXE, 'pcb', 'drc', '--json', '--timeout', '120'] + C, 240)
    dd = parse(o2)
    counts = (dd or {}).get('counts', {})
    print('NET', net, 'GATE conn=', counts.get('Connection Error'),
          'hard=', {k: v for k, v in counts.items() if k != 'Connection Error'}, flush=True)
print('LAST TRY DONE', time.strftime('%H:%M:%S'), flush=True)
