#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重启后对 6 块老板跑真实 DRC，取当前残网名单（只读）。

输出：
  .work_route_20261205/q4_drc/<board>.json       原始 DRC
  .work_route_20261205/q4_drc/<board>.nets.json  {"nets":[...],"counts":{...}}

用法：python work/q4_drc6.py [--boards a,b]
"""
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
from edalock import eda_lock  # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
RESUME = os.path.join(ROOT, '.work_route_20261205/q4_resume.json')
OUT = os.path.join(ROOT, '.work_route_20261205/q4_drc')
POWER = {'GND', '+5V', '+VLED', ''}
SIX = ['B01_SUPERVISOR', 'B03-2_MEMORY', 'B03-3_MEMORY',
       'B04R_CONV1-2', 'B04R_CONV1-5', 'B04R_CONV1-8']


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def call(args, timeout=1800):
    r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


def jl(t):
    i = t.find('{')
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(t[i:])[0]
    except Exception:
        return None


def live_window():
    rc, so = call(['health'], 60)
    d = jl(so) or {}
    w = ((d.get('found') or {}).get('raw') or {}).get('windows') or []
    return w[0]['windowId'] if w else None


def signal_nets(d):
    """从 DRC JSON 里取未连的信号网（排除电源）。"""
    import collections
    c = collections.Counter()
    nets = set()

    def walk(n):
        if isinstance(n, dict):
            et = n.get('errorType') or n.get('rule')
            if isinstance(et, str):
                c[et] += 1
                if et == 'Connection Error':
                    nm = (n.get('net') or '')
                    ex = (n.get('explanation') or {}).get('errData') or {}
                    nm = (nm or ex.get('net') or '').strip()
                    if nm and nm not in POWER:
                        nets.add(nm)
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(d.get('result') or d)
    if isinstance(d.get('counts'), dict):
        c = collections.Counter({k: int(v) for k, v in d['counts'].items()})
        for v in d.get('violations') or []:
            if (v.get('rule') or v.get('errorType')) == 'Connection Error':
                nm = (v.get('net') or '').strip()
                if nm and nm not in POWER:
                    nets.add(nm)
    return sorted(nets), dict(c)


def main():
    a = sys.argv[1:]
    want = set(SIX)
    if '--boards' in a:
        want = {x.strip() for x in a[a.index('--boards') + 1].split(',') if x.strip()}
    meta = json.load(open(RESUME, encoding='utf-8'))['signal_rework']
    os.makedirs(OUT, exist_ok=True)
    win = live_window()
    if not win:
        log('!! 没有 EDA 窗口')
        return 2
    log('window %s' % win)
    cur = None
    bad = []
    for b in SIX:
        if b not in want:
            continue
        m = meta[b]
        proj, pcb = m['proj'], m['pcb']
        with eda_lock(timeout=3600, tag='q4-drc'):
            if proj != cur:
                rc, so = call(['project', 'open', '--project-uuid', proj,
                               '--window', win, '--allow-discard-unsaved',
                               '--skip-version-check'], 900)
                if not (jl(so) or {}).get('result'):
                    log('!! 工程 %s 打开失败，改用 doc 探测' % proj[:8])
                else:
                    cur = proj
                time.sleep(3)
            rc, so = call(['pcb', 'drc', '--json', '--doc', pcb, '--window', win], 1800)
            d = jl(so)
            if not d:
                log('!! %s DRC 失败 rc=%s %s' % (b, rc, so[-160:]))
                bad.append(b)
                continue
            with open(os.path.join(OUT, b + '.json'), 'w', encoding='utf-8') as f:
                json.dump(d, f, ensure_ascii=False)
            nets, counts = signal_nets(d)
            with open(os.path.join(OUT, b + '.nets.json'), 'w', encoding='utf-8') as f:
                json.dump({'board': b, 'nets': nets, 'counts': counts}, f,
                          ensure_ascii=False, indent=1)
            log('%-16s 残网 %2d %s | counts=%s' % (b, len(nets), nets[:6], counts))
    log('DONE 失败 %d: %s' % (len(bad), bad))
    return 0 if not bad else 1


if __name__ == '__main__':
    raise SystemExit(main())
