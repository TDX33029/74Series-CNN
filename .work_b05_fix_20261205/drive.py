#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B05 全流程驱动：等 4 块离线计划 → 串行写板 → 真实 DRC → 接缝验收。

usage: drive.py
"""
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
FIX = os.path.join(ROOT, '.work_b05_fix_20261205')
PRJ = '2a6c04d9a5634c1a9af943051daac1b3'
DOC = {'1': '65990a1f5e3909e3', '2': '9482b1341e5d5a16',
       '3': '0913299119161902', '4': '52c5ea1d2944005e'}
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def run(cmd, timeout=7200, cwd=ROOT):
    r = subprocess.run(cmd, capture_output=True, text=True, encoding='utf-8',
                       errors='replace', env=ENV, timeout=timeout, cwd=cwd)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


def win():
    rc, txt = run(['easyeda', 'health'], timeout=180)
    i = txt.find('{')
    d = json.JSONDecoder().raw_decode(txt[i:])[0]
    ws = ((d.get('found') or {}).get('raw') or {}).get('windows') or []
    for w in ws:
        if (w.get('context') or {}).get('projectUuid') == PRJ:
            return w['windowId']
    return ws[0]['windowId'] if ws else None


def wait_plans(max_h=4):
    t0 = time.time()
    while time.time() - t0 < max_h * 3600:
        missing = [b for b in DOC if not os.path.exists(os.path.join(FIX, 'out', 'b' + b,
                                                                     'plan_final.json'))]
        if not missing:
            log('4 块计划就绪')
            return True
        log('等待计划: %s' % missing)
        time.sleep(120)
    return False


def apply_board(b, w):
    plan = os.path.join(FIX, 'out', 'b%s' % b, 'plan_final.json')
    tag = os.path.join(FIX, 'out', 'b%s' % b, 'apply')
    log('写板 b%s' % b)
    rc, txt = run([sys.executable, os.path.join(ROOT, '.work_b05r_route_20261202', 'apply_plan.py'),
                   w, PRJ, DOC[b], plan, '15', tag], timeout=14400)
    open(tag + '.log', 'w', encoding='utf-8').write(txt)
    log('  写板 rc=%d %s' % (rc, txt.strip().splitlines()[-1] if txt.strip() else ''))
    return rc, txt


def drc(b, w):
    rc, txt = run(['easyeda', 'pcb', 'drc', '--project', PRJ, '--doc', DOC[b],
                   '--window', w], timeout=3600)
    p = os.path.join(FIX, 'out', 'b%s' % b, 'drc.json')
    open(p, 'w', encoding='utf-8').write(txt)
    i = txt.find('{')
    try:
        d = json.JSONDecoder().raw_decode(txt[i:])[0]
    except Exception:
        return {'error': 'unparsable', 'raw': txt[-300:]}
    rows = []

    def walk(n):
        if isinstance(n, list):
            for x in n:
                walk(x)
        elif isinstance(n, dict):
            if n.get('errorType'):
                rows.append(n)
            for v in n.values():
                walk(v)
    walk(d.get('result') or d)
    summ = {}
    nets = {}
    for r in rows:
        t = r['errorType']
        summ[t] = summ.get(t, 0) + 1
        if 'onnection' in t:
            for k in ('net', 'netName', 'net1', 'net2'):
                if r.get(k):
                    nets[r[k]] = nets.get(r[k], 0) + 1
    return {'summary': summ, 'conn_nets': nets, 'total': len(rows)}


def main():
    w = win()
    if not w:
        log('没有可用窗口')
        return 2
    log('window %s' % w)
    if not wait_plans():
        log('等计划超时')
        return 3
    out = {}
    for b in ('1', '2', '3', '4'):
        rc, _ = apply_board(b, w)
        d = drc(b, w)
        out[b] = {'apply_rc': rc, 'drc': d}
        log('  板%s DRC %s' % (b, d.get('summary')))
    json.dump(out, open(os.path.join(FIX, 'drive_report.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    log('完成，报告 %s' % os.path.join(FIX, 'drive_report.json'))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
