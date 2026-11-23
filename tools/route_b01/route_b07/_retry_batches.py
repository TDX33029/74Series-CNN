"""Retry the 13 skipped nets in small groups; gate every group with DRC."""
import json
import os
import subprocess
import sys
import time

BASE = r'D:\Document\tempPrj\74Series-CNN'
OUT = os.path.join(BASE, 'tools', 'route_b01', 'route_b07')
EXE = r'C:\Users\Lenovo\.local\bin\easyeda.EXE'
DOC = '000c8f570cc54920'
PROJECT = '74CNN-BRD'
POWER = ['GND', '+5V', '+VLED']
LOG = os.path.join(OUT, '_retry_log.jsonl')

GROUPS = [
    ['$2N959', '$2N961', '$2N962', '$2N971', '$2N973', '$2N974'],
    ['LEDPWR_A'],
    ['POOL2_OUT_DATA1', 'POOL2_OUT_DATA2'],
    ['POOL2_OUT_DATA4', 'POOL2_OUT_DATA6'],
    ['POOL2_OUT_DATA7', 'RESET_N'],
]


def window():
    return open(os.path.join(OUT, '_window.txt'), encoding='utf-8').read().strip()


def common():
    return ['--doc', DOC, '--project', PROJECT, '--window', window()]


def run(args, timeout=360):
    try:
        cp = subprocess.run(args, cwd=BASE, capture_output=True, text=True,
                            encoding='utf-8', errors='replace', timeout=timeout)
        return cp.returncode, (cp.stdout or '') + (cp.stderr or '')
    except subprocess.TimeoutExpired:
        return -99, 'TIMEOUT'


def parse(s):
    i = s.find('{')
    if i < 0:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(s[i:])
        return obj
    except Exception:
        return None


def main():
    for gi, nets in enumerate(GROUPS):
        t0 = time.time()
        args = [EXE, 'pcb', 'autoroute', '--layers', '1,2,15,16,17,18', '--timeout', '4m']
        for n in nets:
            args += ['--net', n]
        for n in POWER:
            args += ['--ignore-net', n]
        args += common()
        rc, out = run(args, timeout=330)
        d = parse(out)
        router = (d or {}).get('router', {})
        if rc == -99 or 'no connector' in out.lower() or 'connector disconnected' in out.lower():
            print('GROUP', gi, 'connector issue, recovering', flush=True)
            rr, ro = run([sys.executable, os.path.join(BASE, 'tools', 'eda_recover.py'), '--recover'], timeout=240)
            import re
            m = re.search(r"windows=\[(['\"])([0-9a-f-]{36})\1\]", ro)
            if m:
                open(os.path.join(OUT, '_window.txt'), 'w', encoding='utf-8').write(m.group(2))
            run([EXE, 'doc', 'open', DOC] + common(), timeout=120)
            args = args[:-len(common())] + common()
            rc, out = run(args, timeout=330)
            d = parse(out)
            router = (d or {}).get('router', {})
        print('GROUP', gi, nets, 'router=', router, flush=True)
        run([EXE, 'pcb', 'save'] + common(), timeout=180)
        run([EXE, 'doc', 'reload', DOC] + common(), timeout=240)
        rc2, o2 = run([EXE, 'pcb', 'drc', '--json', '--timeout', '120'] + common(), timeout=300)
        dd = parse(o2)
        counts = (dd or {}).get('counts', {})
        hard = {k: v for k, v in counts.items() if k != 'Connection Error'}
        print('GROUP', gi, 'GATE conn=', counts.get('Connection Error'), 'hard=', hard,
              'elapsed=', round(time.time() - t0, 1), flush=True)
        with open(LOG, 'a', encoding='utf-8') as f:
            f.write(json.dumps({'group': gi, 'nets': nets, 'router': router,
                                'conn': counts.get('Connection Error'), 'hard': hard,
                                'elapsedSec': round(time.time() - t0, 1)}, ensure_ascii=False) + '\n')
        if hard:
            print('HARD VIOLATIONS - stopping', flush=True)
            break
    print('RETRY DONE', time.strftime('%H:%M:%S'), flush=True)


if __name__ == '__main__':
    main()
