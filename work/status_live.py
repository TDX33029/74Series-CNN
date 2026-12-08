#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01~B03 / B04R / B11~B13 现场盘点（原生 DRC，只读）。

背景（2026-12-08）：
  连接器的「文档清单」接口在 EDA V4.1.126 下失效（`pcb docs` 恒 0、
  `doc ls` 报 schematic.pages.list failed），`doc open <uuid>` 也因此失败。
  但官方 API 仍可用：
    eda.dmt_Pcb.getAllPcbsInfo()              列出本工程全部 PCB
    eda.dmt_EditorControl.openDocument(uuid)  按 uuid 打开
  所以这里先用 debug exec 打开文档，再走 `pcb drc --json --doc <uuid>`。

usage: python work/status_live.py [--only b1,b2] [--redo]
产物：.work_route_20261205/status_live.json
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
import groups as G  # noqa: E402,F401
from edalock import eda_lock  # noqa: E402

OUT = '.work_route_20261205/status_live.json'
POWER = {'GND', '+5V', '+VLED'}
ORIG = '86c1d8c59be2462ebb49fab075a5c297'      # 74CNN-BRD，88 个原始板
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def jl(t):
    i = min([k for k in (t.find('{'), t.find('[')) if k >= 0] or [-1])
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(t[i:])[0]
    except Exception:
        return None


def cli(args, timeout=600):
    r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


def find_window():
    rc, so = cli(['health'], 90)
    d = jl(so) or {}
    ws = d.get('windows') or ((d.get('found') or {}).get('raw') or {}).get('windows') or []
    return ws[0]['windowId'] if ws else None


def open_project(proj, w):
    rc, so = cli(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                  '--skip-version-check', '--window', w], 900)
    d = jl(so) or {}
    if (d.get('result') or {}).get('uuid') == proj or (d.get('result') or {}).get('verified'):
        return True
    rc, so2 = cli(['project', 'info', '--window', w], 180)
    ctx = (jl(so2) or {}).get('context') or {}
    return ctx.get('projectUuid') == proj


def pcbs(w, proj, tries=8):
    """工程切换后文档树是**异步**加载的（实测 openProject=true 时立刻查是 0，
    等 5s 才出来 88 个）。必须轮询到非空，否则会把「还没加载」当成「没有板」。"""
    code = ('const r = await eda.dmt_Pcb.getAllPcbsInfo();'
            ' return r.map(x=>[x.parentBoardName, x.uuid]);')
    last = {}
    for i in range(tries):
        rc, so = cli(['debug', 'exec', '--window', w, '--timeout', '120', '--code', code], 600)
        d = jl(so) or {}
        v = (d.get('result') or {}).get('value') or []
        last = {a: b for a, b in v}
        if last:
            return last
        time.sleep(5)
    return last


def open_doc(w, uuid):
    code = ("const t = await eda.dmt_EditorControl.openDocument('%s');"
            ' return String(t);' % uuid)
    rc, so = cli(['debug', 'exec', '--window', w, '--timeout', '120', '--code', code], 600)
    d = jl(so) or {}
    return ((d.get('context') or {}).get('documentUuid') == uuid)


def drc(w, uuid):
    # rc=1 只是「原生判定未通过（有 Connection Error）」，JSON 依然有效；
    # 判「有没有跑成」只看 JSON 里有没有 counts/violations（K81）。
    rc, so = cli(['pcb', 'drc', '--json', '--doc', uuid, '--window', w], 2400)
    d = jl(so or '')
    if not isinstance(d, dict) or not ('counts' in d or 'violations' in d):
        return {'status': 'NO_DRC', 'rc': rc, 'tail': (so or '')[-200:]}
    counts = {k: int(v) for k, v in (d.get('counts') or {}).items()}
    pads = vias = 0
    sig = set()
    for v in d.get('violations') or []:
        if v.get('rule') != 'Connection Error':
            continue
        nm = (v.get('net') or '').strip()
        if nm in POWER:
            if 'Pad' in (v.get('objType') or ''):
                pads += 1
            elif 'Via' in (v.get('objType') or ''):
                vias += 1
        elif nm:
            sig.add(nm)
    return {'status': 'PASS' if counts.get('Clearance Error', 0) == 0 else 'FAIL',
            'counts': counts, 'pwr_pads': pads, 'pwr_vias': vias,
            'unconnected_sig': sorted(sig)}


def targets():
    jobs = [(ORIG, 'B01_SUPERVISOR'), (ORIG, 'B02_TIMING')]
    jobs += [(ORIG, 'B03-%d_MEMORY' % i) for i in range(1, 9)]
    jobs += [(ORIG, b) for b in ('B11-1_BUSFAB', 'B11-2_BUSFAB', 'B12-1_HOSTIO',
                                'B12-2_HOSTIO', 'B12-3_HOSTIO', 'B13_LUT_REF')]
    sp = json.load(open('tools/split_rebuild_20261126/.work/auth/split_projects.json',
                       encoding='utf-8'))
    for g in ('B04R_CONV1', 'B11A_BUSFAB', 'B12A_HOSTIO', 'B13A_LUT'):
        v = sp.get(g) or {}
        for name in sorted((v.get('boards') or {})):
            jobs.append((v['uuid'], name))
    return jobs


def main():
    a = sys.argv[1:]
    only = set(a[a.index('--only') + 1].split(',')) if '--only' in a else None
    redo = '--redo' in a
    res = json.load(open(OUT, encoding='utf-8')) if os.path.exists(OUT) else {}
    w = find_window()
    if not w:
        log('!! 无窗口'); return 2
    log('window %s' % w)
    by = {}
    for proj, b in targets():
        by.setdefault(proj, []).append(b)
    for proj, names in by.items():
        want = [n for n in names if (only is None or n in only)
                and (redo or res.get(n, {}).get('status') not in ('PASS', 'FAIL'))]
        if not want:
            continue
        if not open_project(proj, w):
            log('!! 工程打不开 %s' % proj)
            for n in want:
                res[n] = {'status': 'ERR', 'error': 'project open failed'}
            continue
        idx = pcbs(w, proj)
        log('工程 %s：%d 个 PCB，待测 %d' % (proj[:8], len(idx), len(want)))
        for n in want:
            u = idx.get(n)
            if not u:
                log('  %-18s 找不到 PCB 文档' % n)
                res[n] = {'status': 'ERR', 'error': 'no pcb doc'}
                continue
            t0 = time.time()
            if not open_doc(w, u):
                res[n] = {'status': 'ERR', 'error': 'openDocument failed'}
                log('  %-18s 打开失败 %s' % (n, u))
                continue
            r = drc(w, u)
            r['uuid'] = u
            r['project'] = proj
            r['sec'] = int(round(time.time() - t0))
            r['at'] = time.strftime('%Y-%m-%d %H:%M')
            res[n] = r
            log('  %-18s %-6s %s 电源脚=%-3s 信号残=%d %ss'
                % (n, r.get('status'), json.dumps(r.get('counts') or {}, ensure_ascii=False),
                   r.get('pwr_pads'), len(r.get('unconnected_sig') or []), r.get('sec')))
            json.dump(res, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    json.dump(res, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log('DONE')
    return 0


if __name__ == '__main__':
    with eda_lock(timeout=28800, tag='status-live'):
        raise SystemExit(main())
