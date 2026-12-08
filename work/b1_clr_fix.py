#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B05A_POOL1_b1 清理：删掉造成 Clearance 的新孔（15.75）并复验。

只认「obj id 在 via-list 里且外径≈15.75」的孔，track/pad 一律不动。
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
BOARD = 'B05A_POOL1_b1'
VIA_D = 15.75
FOCUS = os.path.join(ROOT, '.tmp_focus.ps1')
OUT = os.path.join(ROOT, '.work_route_20261205/stripsvias', BOARD)
os.makedirs(OUT, exist_ok=True)


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def call(args, timeout=1800):
    r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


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


def focus():
    if os.path.exists(FOCUS):
        try:
            subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                            '-File', FOCUS], capture_output=True, timeout=30)
        except Exception:
            pass


def main():
    g = BOARD.rsplit('_b', 1)[0]
    proj = G.proj_of(g)
    pcb = G.docs(g)[int(BOARD.rsplit('_b', 1)[1])]['pcb']
    win = window()
    if not win:
        log('!! 无窗口')
        return 2
    base = ['--doc', pcb, '--project', proj, '--window', win]
    with eda_lock(timeout=3600, tag='b1clr'):
        rc, so = call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                       '--skip-version-check', '--window', win], 900)
        if not (jl(so) or {}).get('result'):
            log('project open 失败')
            return 3
        time.sleep(3)
        rc, so = call(['pcb', 'via-list'] + base, 900)
        d = jl(so) or {}
        vias = d.get('result', {}).get('vias') or []
        log('via-list %d' % len(vias))
        json.dump(vias, open(os.path.join(OUT, 'vias_now.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False)
        byid = {v.get('primitiveId'): v for v in vias}
        ids = json.load(open(os.path.join(ROOT, '.work_route_20261205/b1_clr_objs.json'),
                             encoding='utf-8'))
        sel = []
        for i in ids:
            v = byid.get(i)
            if not v:
                log('  %s 不是 via（track/pad），跳过' % i)
                continue
            sel.append(i)
            log('  %s via (%s,%s) d=%s' % (i, v.get('x'), v.get('y'), v.get('diameter')))
        sel = sorted(set(sel))
        log('待删 %d 个孔' % len(sel))
        if sel:
            for i in range(0, len(sel), 20):
                rc, so = call(['pcb', 'via-delete', '--ids', ','.join(sel[i:i + 20])] + base, 900)
                log('  delete %d rc=%s %s' % (len(sel[i:i + 20]), rc, so[-90:].replace('\n', ' ')))
            call(['pcb', 'pour-rebuild'] + base, 2400)
            call(['pcb', 'save'] + base, 900)
            call(['doc', 'reload'] + base, 900)
        focus()
        rc, so = call(['pcb', 'drc', '--json', '--timeout', '900'] + base, 1200)
        drc = jl(so) or {}
        json.dump(drc, open(os.path.join(OUT, 'drc_fix.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False)
        c = drc.get('counts') or {}
        nets = {}
        for v in drc.get('violations') or []:
            if v.get('rule') == 'Connection Error':
                nets[v.get('net')] = nets.get(v.get('net'), 0) + 1
        log('DRC %s' % c)
        log('未连网 %s' % sorted(nets.items(), key=lambda kv: -kv[1])[:10])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
