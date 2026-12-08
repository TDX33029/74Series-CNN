#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""删掉「我们打的 15.75 小孔」中被 DRC 判为 Clearance/钻孔间距违规的那些，再复验。

判据只认：obj id 出现在 drc 的 Clearance Error 里 **且** via-list 里该 id 的外径≈15.75。
其它（走线/焊盘/24 mil 信号孔）一律不动。

usage: python work/via_kill.py <board> <drc.json> [<board2> <drc2> ...]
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


def one(board, drcpath):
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
    rc, so = call(['pcb', 'via-list', '--fast'] + base, 900)
    vias = (jl(so) or {}).get('result', {}).get('vias') or []
    byid = {v.get('primitiveId'): v for v in vias}
    drc = json.load(open(drcpath, encoding='utf-8'))
    sel = set()
    for v in drc.get('violations') or []:
        if v.get('rule') not in ('Clearance Error', 'Hole Clearance Error',
                                 'Hole To Hole', 'Drill'):
            continue
        for o in v.get('objs') or []:
            vv = byid.get(o)
            if vv and abs(float(vv.get('diameter') or 0) - 15.75) < 0.6:
                sel.add(o)
    log('%s 违规小孔 %d 个' % (board, len(sel)))
    if sel:
        sl = sorted(sel)
        for i in range(0, len(sl), 20):
            rc, so = call(['pcb', 'via-delete', '--ids', ','.join(sl[i:i + 20])] + base, 900)
            log('  delete %d rc=%s' % (len(sl[i:i + 20]), rc))
        call(['pcb', 'pour-rebuild'] + base, 2400)
        call(['pcb', 'save'] + base, 900)
        call(['doc', 'reload'] + base, 900)
    if os.path.exists(FOCUS):
        try:
            subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                            '-File', FOCUS], capture_output=True, timeout=30)
        except Exception:
            pass
    rc, so = call(['pcb', 'drc', '--json', '--timeout', '900'] + base, 1200)
    d2 = jl(so) or {}
    c = d2.get('counts') or {}
    nets = {}
    for v in d2.get('violations') or []:
        if v.get('rule') == 'Connection Error':
            nets[v.get('net')] = nets.get(v.get('net'), 0) + 1
    json.dump(d2, open(os.path.dirname(drcpath) + '/drc_kill.json', 'w', encoding='utf-8'),
              ensure_ascii=False)
    log('%s 复验 %s 电源未连 %s' % (board, c,
                                  {k: v for k, v in nets.items()
                                   if k in ('GND', '+5V', '+VLED')}))


def main():
    a = sys.argv[1:]
    if not window():
        log('!! 无窗口')
        return 2
    with eda_lock(timeout=7200, tag='viakill'):
        for i in range(0, len(a) - 1, 2):
            one(a[i], a[i + 1])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
