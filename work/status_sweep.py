#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01~B04 / B11~B13 状态盘点：逐板现场原生 DRC（只读）。

产物：.work_route_20261205/status_other.json
判据（与全批审计同口径）：
  * Clearance Error == 0
  * 电源（GND/+5V/+VLED）未连焊盘数
  * 非电源未连信号网集合
"""
import json
import os
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import groups as G  # noqa: E402

AUTH = 'tools/split_rebuild_20261126/.work/auth/split_projects.json'
OUT = '.work_route_20261205/status_other.json'
POWER = {'GND', '+5V', '+VLED'}
OLD_PROJ = '86c1d8c59be2462ebb49fab075a5c297'


def jl(t):
    i = min([k for k in (t.find('{'), t.find('[')) if k >= 0] or [-1])
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(t[i:])[0]
    except Exception:
        return None


def targets():
    out = []
    bp = json.load(open('BOARD_PROCESS_ORDER.json', encoding='utf-8'))
    for e in bp.get('done') or []:
        b = e.get('board') or ''
        if b.startswith(('B01', 'B02', 'B03')):
            out.append((b, OLD_PROJ, e['pcb']))
    sp = json.load(open(AUTH, encoding='utf-8'))
    for g in ('B04R_CONV1', 'B11A_BUSFAB', 'B12A_HOSTIO', 'B13A_LUT'):
        v = sp.get(g) or {}
        for name, b in (v.get('boards') or {}).items():
            out.append((name, v['uuid'], b.get('p')))
    return out


def scan(name, proj, pcb):
    try:
        G.ensure_project(proj)
    except Exception:
        pass
    t0 = time.time()
    rc, so = G.call(proj, ['pcb', 'drc', '--json', '--doc', pcb, '--project', proj],
                    timeout=2400)
    d = jl(so or '')
    if not isinstance(d, dict) or not ('counts' in d or 'violations' in d):
        return {'status': 'NO_DRC', 'tail': (so or '')[-160:]}
    counts = {k: int(v) for k, v in (d.get('counts') or {}).items()}
    pads = 0
    sig = set()
    for v in d.get('violations') or []:
        if v.get('rule') != 'Connection Error':
            continue
        nm = (v.get('net') or '').strip()
        if nm in POWER:
            if 'Pad' in (v.get('objType') or ''):
                pads += 1
        elif nm:
            sig.add(nm)
    return {'status': 'PASS' if counts.get('Clearance Error', 0) == 0 else 'FAIL',
            'counts': counts, 'pwr_pads': pads, 'unconnected_sig': sorted(sig),
            'sec': int(round(time.time() - t0))}


def main():
    res = {}
    if os.path.exists(OUT):
        res = json.load(open(OUT, encoding='utf-8'))
    tg = targets()
    print('待盘点 %d 块' % len(tg), flush=True)
    for (name, proj, pcb) in tg:
        if name in res and res[name].get('status') in ('PASS', 'FAIL'):
            continue
        try:
            r = scan(name, proj, pcb)
        except Exception as e:
            r = {'status': 'ERR', 'error': str(e)[:160]}
        res[name] = r
        print('%-18s %-5s %s pads=%s sig=%d %ss'
              % (name, r.get('status'), json.dumps(r.get('counts') or {}, ensure_ascii=False),
                 r.get('pwr_pads'), len(r.get('unconnected_sig') or []), r.get('sec')),
              flush=True)
        json.dump(res, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    with G.lock('status-other', timeout=21600):
        raise SystemExit(main())
