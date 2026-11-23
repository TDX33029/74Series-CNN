"""Sequential buffered autoroute driver for B07-2_POOL2 (single EDA window)."""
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
LAYERS = '1,2,15,16,17,18'
POWER = ['GND', '+5V', '+VLED']
WINDOW_FILE = os.path.join(OUT, '_window.txt')
LOG = os.path.join(OUT, '_batch_log.jsonl')
DEADLINE = time.time() + 75 * 60  # 75 min hard cap for the whole routing phase


def window():
    with open(WINDOW_FILE, encoding='utf-8') as f:
        return f.read().strip()


def common():
    return ['--doc', DOC, '--project', PROJECT, '--window', window()]


def run(args, timeout=600):
    try:
        cp = subprocess.run(args, cwd=BASE, capture_output=True, text=True,
                            encoding='utf-8', errors='replace', timeout=timeout)
        return cp.returncode, (cp.stdout or '') + (cp.stderr or '')
    except subprocess.TimeoutExpired:
        return -99, 'TIMEOUT'


def parse_json_blob(s):
    i = s.find('{')
    if i < 0:
        return None
    try:
        obj, _ = json.JSONDecoder().raw_decode(s[i:])
        return obj
    except Exception:
        return None


def recover():
    print('RECOVER: running eda_recover.py --recover', flush=True)
    rc, out = run([sys.executable, os.path.join(BASE, 'tools', 'eda_recover.py'), '--recover'], timeout=240)
    print('RECOVER rc=', rc, 'tail=', out[-600:], flush=True)
    m = re.search(r"windows=\[(['\"])([0-9a-f-]{36})\1\]", out)
    if not m:
        m = re.search(r'windowId["\s:]+([0-9a-f-]{36})', out)
    if not m:
        raise RuntimeError('could not parse recovered window id')
    neww = m.group(2) if m.lastindex and m.lastindex >= 2 else m.group(1)
    with open(WINDOW_FILE, 'w', encoding='utf-8') as f:
        f.write(neww)
    rc, out = run([EXE, 'doc', 'open', DOC] + common(), timeout=120)
    print('RECOVER reopen:', rc, out[-300:], flush=True)
    return neww


import re

def drc_counts():
    rc, out = run([EXE, 'pcb', 'drc', '--json', '--timeout', '120'] + common(), timeout=240)
    d = parse_json_blob(out)
    if not d:
        return None, out
    return d, out


def repair_hard(hard_names, batch_idx):
    """Rip up nets that introduced hard violations, then re-gate."""
    print('REPAIR rip_up nets=', hard_names, flush=True)
    args = [EXE, 'pcb', 'rip-up']
    for n in hard_names:
        args += ['--net', n]
    args += common()
    rc, out = run(args, timeout=180)
    print('REPAIR rip rc=', rc, out[-400:], flush=True)
    run([EXE, 'pcb', 'save'] + common(), timeout=120)
    run([EXE, 'doc', 'reload', DOC] + common(), timeout=180)
    d, out = drc_counts()
    return d


def main():
    start = int(sys.argv[1]) if len(sys.argv) > 1 else 1
    batches = json.load(open(os.path.join(OUT, '_routing_batches.json'), encoding='utf-8'))['batches']
    print('BATCHES', len(batches), 'start', start, 'deadline', time.strftime('%H:%M:%S', time.localtime(DEADLINE)), flush=True)
    hard_total = 0
    routed_total = 0
    for bi in range(start, len(batches)):
        if time.time() > DEADLINE:
            print('DEADLINE reached at batch', bi, '- remaining nets marked SKIPPED for user', flush=True)
            with open(LOG, 'a', encoding='utf-8') as f:
                f.write(json.dumps({'batch': bi, 'status': 'skipped-deadline',
                                    'nets': batches[bi], 'ts': time.time()}, ensure_ascii=False) + '\n')
            continue
        nets = batches[bi]
        t0 = time.time()
        args = [EXE, 'pcb', 'autoroute', '--layers', LAYERS]
        for n in nets:
            args += ['--net', n]
        for n in POWER:
            args += ['--ignore-net', n]
        args += common()
        rc, out = run(args, timeout=600)
        d = parse_json_blob(out)
        router = (d or {}).get('router', {})
        if rc == -99 or (d and d.get('ok') is False) or 'no connector' in out.lower() or 'connector disconnected' in out.lower():
            print('BATCH', bi, 'connector issue -> recover', flush=True)
            try:
                recover()
            except Exception as e:
                print('RECOVER FAILED', e, flush=True)
                break
            rc, out = run(args, timeout=600)
            d = parse_json_blob(out)
            router = (d or {}).get('router', {})
        created = (d or {}).get('created', {})
        if d is None:
            print('BATCH', bi, 'NO RESULT rc=', rc, 'out=', out[-500:], flush=True)
        else:
            print('BATCH', bi, 'router', router.get('successNetsCount'), '/', router.get('totalNetsCount'),
                  'failed=', router.get('failedNets'), 'created=', created, flush=True)
        run([EXE, 'pcb', 'save'] + common(), timeout=180)
        run([EXE, 'doc', 'reload', DOC] + common(), timeout=240)
        drc, drawo = drc_counts()
        counts = (drc or {}).get('counts', {})
        conn = counts.get('Connection Error', 0)
        hard = {k: v for k, v in counts.items() if k != 'Connection Error'}
        hard_sum = sum(hard.values())
        repair_info = None
        if hard_sum > 0:
            hard_nets = set()
            for v in (drc or {}).get('violations', []):
                if v.get('rule') != 'Connection Error' and v.get('net'):
                    hard_nets.add(v['net'])
            hard_nets = sorted(hard_nets) or nets
            print('BATCH', bi, 'HARD VIOLATIONS', hard, '-> repair', flush=True)
            drc2 = repair_hard(hard_nets, bi)
            counts2 = (drc2 or {}).get('counts', {})
            hard2 = {k: v for k, v in counts2.items() if k != 'Connection Error'}
            repair_info = {'nets': hard_nets, 'before': hard, 'after': hard2}
            counts = counts2
            conn = counts.get('Connection Error', 0)
            hard = hard2
            hard_sum = sum(hard.values())
        hard_total += hard_sum
        routed_total += router.get('successNetsCount', 0) or 0
        rec = {'batch': bi, 'nets': nets, 'ts': time.time(),
               'router': router, 'created': created,
               'connectionErrors': conn, 'hardViolations': hard,
               'repair': repair_info, 'elapsedSec': round(time.time() - t0, 1)}
        with open(LOG, 'a', encoding='utf-8') as f:
            f.write(json.dumps(rec, ensure_ascii=False) + '\n')
        print('BATCH', bi, 'GATE conn=', conn, 'hard=', hard, 'elapsed=', rec['elapsedSec'], flush=True)
        if hard_sum > 0:
            print('BATCH', bi, 'HARD STILL PRESENT - STOPPING for manual attention', flush=True)
            break
    print('DONE routed=', routed_total, 'hardTotal=', hard_total, 'time=', time.strftime('%H:%M:%S'), flush=True)


if __name__ == '__main__':
    main()
