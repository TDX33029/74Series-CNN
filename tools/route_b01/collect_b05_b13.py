#!/usr/bin/env python3
"""B05-B13 31 块 PCB 现状诊断 - 只读现场采集。

严格串行（EDA 全局独占），固定窗口；每板依次执行：
  pcb layers / pcb dump --include-copper / pcb drc --json
只写入证据文件（dump/drc/layers 快照），不执行任何 EDA 写操作。
"""
import os
import sys
import json
import time
import subprocess
import datetime

try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except Exception:
    pass

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
OUTDIR = os.path.join(ROOT, 'tools', 'route_b01', 'diag_dumps2')
LOG = os.path.join(OUTDIR, '_collect_progress.log')
WINDOW = os.environ.get('EDA_WINDOW', 'e4db3a00-c620-44e1-b29a-5c2effb77a5d')
START_IDX = int(os.environ.get('START_IDX', '0'))

BOARDS = [
    ('B05-1_POOL1', 'dac4249e06312b35'),
    ('B05-2_POOL1', '36b476940e3fda9d'),
    ('B06-1_CONV2', '1065a48992fe514e'),
    ('B06-2_CONV2', 'b4821cc3c9ac1c41'),
    ('B06-3_CONV2', '3faffcdc699b4571'),
    ('B06-4_CONV2', '8b2be0a7c5d0d05d'),
    ('B06-5_CONV2', '8f37d401e8303546'),
    ('B06-6_CONV2', '55d63dec0f1ca079'),
    ('B06-7_CONV2', 'a2e6de1206f77143'),
    ('B07-1_POOL2', 'd16eb9f60c215e55'),
    ('B07-2_POOL2', '000c8f570cc54920'),
    ('B08-1_FC1', '4f81754cd74e0db5'),
    ('B08-2_FC1', '74569a84d897032a'),
    ('B08-3_FC1', '02934d45a8fe13ce'),
    ('B08-4_FC1', 'bee5fd029b4385d7'),
    ('B08-5_FC1', 'ddfb9317af5b3188'),
    ('B08-6_FC1', '6caed05b388ce0db'),
    ('B09-1_FC2', '8a3a76f2e90b7946'),
    ('B09-2_FC2', '4712cbb3e3f11a83'),
    ('B09-3_FC2', '4236c1ccc276d795'),
    ('B09-4_FC2', '357e1e067f4cd1fb'),
    ('B09-5_FC2', 'b94e38305e494377'),
    ('B09-6_FC2', 'dc4f2f8110611757'),
    ('B10-1_ARGMAX', '69883b70d43d1c78'),
    ('B10-2_ARGMAX', 'fbb1615f3c6c77ed'),
    ('B11-1_BUSFAB', '5f343c18d39c83a3'),
    ('B11-2_BUSFAB', '2e26629e9e9ccc81'),
    ('B12-1_HOSTIO', '82016c92d0eb15b6'),
    ('B12-2_HOSTIO', '0a492c0aa955e7cc'),
    ('B12-3_HOSTIO', '19fcdf94ef2e226b'),
    ('B13_LUT_REF', 'af41eacfd0e7736e'),
]

ENV = os.environ.copy()
ENV['MSYS_NO_PATHCONV'] = '1'


def log(msg):
    line = '[%s] %s' % (datetime.datetime.now().strftime('%H:%M:%S'), msg)
    with open(LOG, 'a', encoding='utf-8') as f:
        f.write(line + '\n')
    print(line, flush=True)


def run(cmd, timeout):
    try:
        p = subprocess.run(cmd, cwd=ROOT, env=ENV, capture_output=True,
                           text=True, encoding='utf-8', errors='replace',
                           timeout=timeout)
        return p.returncode, p.stdout, p.stderr
    except subprocess.TimeoutExpired:
        return -99, '', 'TIMEOUT after %ss' % timeout
    except Exception as e:
        return -98, '', repr(e)


def valid_json(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except Exception:
        return None


def collect(name, uuid):
    dump = os.path.join(OUTDIR, name + '.json')
    drc = os.path.join(OUTDIR, name + '_drc.json')
    lyr = os.path.join(OUTDIR, name + '.layers.json')
    status = {'name': name, 'uuid': uuid, 'layers_ok': False,
              'dump_ok': False, 'drc_ok': False, 'errors': []}

    # 已完整采集则跳过（B05-1 已先行测试）
    if (valid_json(dump) is not None and valid_json(drc) is not None
            and valid_json(lyr) is not None):
        log('%s SKIP (complete)' % name)
        status['layers_ok'] = status['dump_ok'] = status['drc_ok'] = True
        status['skipped'] = True
        return status

    # 1) layers
    t0 = time.time()
    rc, out, err = run(['easyeda', 'pcb', 'layers', '--window', WINDOW,
                        '--doc', uuid], 90)
    try:
        j = json.loads(out)
        if j.get('ok'):
            status['layers_ok'] = True
            with open(lyr, 'w', encoding='utf-8') as f:
                f.write(out)
        else:
            status['errors'].append('layers not ok: %s' % str(j.get('error'))[:200])
    except Exception:
        status['errors'].append('layers bad json: %s' % err[:120])
    log('%s layers rc=%s ok=%s %.1fs' % (name, rc, status['layers_ok'], time.time() - t0))

    # 2) dump
    t0 = time.time()
    rc, out, err = run(['easyeda', 'pcb', 'dump', '--include-copper',
                        '--out', os.path.join('tools', 'route_b01', 'diag_dumps2', name + '.json'),
                        '--window', WINDOW, '--doc', uuid], 120)
    dj = valid_json(dump)
    if dj is not None and 'components' in dj:
        status['dump_ok'] = True
    else:
        status['errors'].append('dump fail: %s' % (err or out)[:160])
    log('%s dump   rc=%s ok=%s %.1fs' % (name, rc, status['dump_ok'], time.time() - t0))

    # 3) drc (exit 1 = native verdict false due to violations, expected)
    t0 = time.time()
    rc, out, err = run(['easyeda', 'pcb', 'drc', '--json', '--timeout', '120',
                        '--window', WINDOW, '--doc', uuid], 160)
    with open(drc, 'w', encoding='utf-8') as f:
        f.write(out)
    with open(drc + '.err', 'w', encoding='utf-8') as f:
        f.write(err)
    rj = valid_json(drc)
    if rj is not None and 'counts' in rj and 'violations' in rj:
        status['drc_ok'] = True
    else:
        status['errors'].append('drc fail: %s' % err[:160])
    log('%s drc    rc=%s ok=%s %.1fs' % (name, rc, status['drc_ok'], time.time() - t0))
    return status


def main():
    os.makedirs(OUTDIR, exist_ok=True)
    log('=== START %d boards (from idx %d), window=%s ===' % (len(BOARDS), START_IDX, WINDOW))
    results = []
    consecutive_fail = 0
    for name, uuid in BOARDS[START_IDX:]:
        s = collect(name, uuid)
        results.append(s)
        if not (s['layers_ok'] and s['dump_ok'] and s['drc_ok']):
            consecutive_fail += 1
        else:
            consecutive_fail = 0
        if consecutive_fail >= 4:
            log('!! 4 consecutive boards failed - EDA likely stuck; STOP for recovery')
            break
    status_path = os.path.join(OUTDIR, '_collect_status.json')
    prev = load_prev = None
    try:
        with open(status_path, encoding='utf-8') as f:
            prev = json.load(f)
    except Exception:
        prev = None
    if isinstance(prev, list):
        by_name = {x['name']: x for x in prev}
        for x in results:
            by_name[x['name']] = x
        results = sorted(by_name.values(), key=lambda x: [b[0] for b in BOARDS].index(x['name']))
    with open(status_path, 'w', encoding='utf-8') as f:
        json.dump(results, f, ensure_ascii=False, indent=2)
    log('=== DONE: ok=%d/%d ===' % (
        sum(1 for s in results if s['layers_ok'] and s['dump_ok'] and s['drc_ok']),
        len(results)))


if __name__ == '__main__':
    main()
