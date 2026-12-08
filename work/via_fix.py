#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""过孔清理（两种）：删「同网同位置的重复孔」和「被判 Physical 的 15.75 孔」。

* dedup：同网、间距 <1 mil 的两个孔只留一个。B07A_b2/B10A_b2 的
  `Hole to Hole distance 0` 就是同一轮里给两个焊盘打到同一点造成的。
* phys ：DRC 报了 Physical Error（外径小于板规则）的 15.75 孔。板规则没放宽时
  这些孔不合法，删掉后交给 power_finish 用 19.685 重打。

usage: python work/via_fix.py <board> <drc.json> [dedup|phys|both]
"""
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import groups as G                                        # noqa: E402
from edalock import eda_lock                              # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
FOCUS = os.path.join(ROOT, '.tmp_focus.ps1')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def call(args, timeout=1200):
    try:
        r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
        return r.returncode, (r.stdout or '') + (r.stderr or '')
    except subprocess.TimeoutExpired:
        return -9, 'timeout'


def jl(t):
    i = min([k for k in (t.find('{'), t.find('[')) if k >= 0] or [-1])
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(t[i:])[0]
    except Exception:
        return None


def window():
    rc, so = call(['health'], 60)
    d = jl(so) or {}
    ws = d.get('windows') or ((d.get('found') or {}).get('raw') or {}).get('windows') or []
    return ws[0]['windowId'] if ws else None


def one(board, drcpath, mode='both'):
    g, no = board.rsplit('_b', 1)
    proj = G.proj_of(g)
    pcb = G.docs(g)[int(no)]['pcb']
    win = window()
    base = ['--doc', pcb, '--project', proj, '--window', win]
    rc, so = call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                   '--skip-version-check', '--window', win], 900)
    if not (jl(so) or {}).get('result'):
        log('%s project open 失败' % board)
        return
    time.sleep(2)
    rc, so = call(['pcb', 'via-list', '--fast'] + base, 1200)
    vias = (jl(so) or {}).get('result', {}).get('vias') or []
    kill = []
    if mode in ('dedup', 'both'):
        seen = {}
        for v in sorted(vias, key=lambda x: (-float(x.get('diameter') or 0))):
            key = (v.get('net'), round(float(v['x']), 1), round(float(v['y']), 1))
            close = None
            for k in seen:
                if k[0] == key[0] and abs(k[1] - key[1]) <= 1.0 and abs(k[2] - key[2]) <= 1.0:
                    close = k
                    break
            if close:
                kill.append(v.get('primitiveId'))
            else:
                seen[key] = v.get('primitiveId')
    if mode in ('phys', 'both'):
        drc = json.load(open(drcpath, encoding='utf-8'))
        byid = {v.get('primitiveId'): v for v in vias}
        for vio in drc.get('violations') or []:
            if vio.get('rule') != 'Physical Error':
                continue
            for o in vio.get('objs') or []:
                v = byid.get(o)
                if v and abs(float(v.get('diameter') or 0) - 15.75) < 0.6:
                    kill.append(o)
    kill = sorted(set(k for k in kill if k))
    log('%s 待删 %d 个' % (board, len(kill)))
    if not kill:
        return
    for i in range(0, len(kill), 20):
        rc, so = call(['pcb', 'via-delete', '--ids', ','.join(kill[i:i + 20])] + base, 900)
        log('  delete %d rc=%s' % (len(kill[i:i + 20]), rc))
    call(['pcb', 'pour-rebuild'] + base, 2400)
    call(['pcb', 'save'] + base, 900)
    call(['doc', 'reload'] + base, 900)


def main():
    argv = sys.argv[1:]
    mode = 'both'
    if '--mode' in argv:
        mode = argv[argv.index('--mode') + 1]
    a = []
    skip = False
    for i, x in enumerate(argv):
        if skip:
            skip = False
            continue
        if x == '--mode':
            skip = True
            continue
        if not x.startswith('--'):
            a.append(x)
    if not window():
        log('!! 无窗口')
        return 2
    with eda_lock(timeout=7200, tag='viafix'):
        i = 0
        while i + 1 < len(a):
            try:
                one(a[i], a[i + 1], mode)
            except Exception as e:
                log('%s FAIL %s' % (a[i], str(e)[:160]))
            i += 2
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
