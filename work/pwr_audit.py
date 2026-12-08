#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全批「电源连通性」独立审计（E5：主控自己读原生 DRC，不看任何 rec.json）。

逐板跑 `pcb drc --json`，统计：
  * Clearance / Physical 等硬违规条数
  * 电源网（GND/+5V/+VLED）未连的**焊盘**个数（Pad 对象）
  * 电源网未连的**过孔**个数（Via 对象，孤立孔不影响电气，只登记）
  * 信号网未连集合（应与计划 failed 一致）

usage: python work/pwr_audit.py [--only a,b] [--reuse]
       --reuse 只聚合已存 detail，不再碰 EDA
"""
import json
import os
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
import groups as G  # noqa: E402

OUT = os.path.join(ROOT, '.work_route_20261205/out')
RES = os.path.join(ROOT, '.work_route_20261205/drc_sweep.json')
DET = os.path.join(ROOT, '.work_route_20261205/pwr_audit.json')
POWER = {'GND', '+5V', '+VLED'}


def jl(t):
    i = t.find('{')
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(t[i:])[0]
    except Exception:
        return None


def doc_of(b):
    if '_b' in b:
        g, no = b.rsplit('_b', 1)
        return G.proj_of(g), G.docs(g)[int(no)]['pcb']
    meta = json.load(open(os.path.join(ROOT, '.work_route_20261205/q4_resume.json'),
                          encoding='utf-8'))
    ent = (meta.get('signal_rework') or {}).get(b) or {}
    return ent.get('proj'), ent.get('pcb')


def scan(b):
    proj, pcb = doc_of(b)
    if not proj or not pcb:
        return {'status': 'SKIP'}
    try:
        G.ensure_project(proj)
    except Exception:
        pass
    t0 = time.time()
    rc, so = G.call(proj, ['pcb', 'drc', '--json', '--doc', pcb, '--project', proj],
                    timeout=2400)
    d = jl(so or '')
    if not d:
        return {'status': 'NO_DRC', 'rc': rc, 'tail': (so or '')[-200:]}
    counts = {k: int(v) for k, v in (d.get('counts') or {}).items()}
    pad, via, nets = 0, 0, set()
    for v in d.get('violations') or []:
        if v.get('rule') not in ('Connection Error', 'No Connection'):
            continue
        nm = (v.get('net') or '').strip()
        if nm not in POWER:
            if nm:
                nets.add(nm)
            continue
        t = v.get('objType') or ''
        if 'Pad' in t:
            pad += 1
        elif 'Via' in t:
            via += 1
    return {'status': 'PASS' if counts.get('Clearance Error', 0) == 0 else 'FAIL',
            'counts': counts, 'pwr_pads': pad, 'pwr_vias': via,
            'unconnected_sig': sorted(nets), 'sec': int(round(time.time() - t0))}


def main():
    a = sys.argv[1:]
    reuse = '--reuse' in a
    only = set()
    if '--only' in a:
        only = {x for x in a[a.index('--only') + 1].split(',') if x}
    res = {}
    if os.path.exists(DET):
        res = json.load(open(DET, encoding='utf-8'))
    boards = sorted((json.load(open(RES, encoding='utf-8')) if os.path.exists(RES) else {}))
    if only:
        boards = [b for b in boards if b in only]
    if not reuse:
        for b in boards:
            r = scan(b)
            res[b] = r
            print('%-18s %-5s %s pads=%s vias=%s %ss'
                  % (b, r.get('status'), json.dumps(r.get('counts') or {}, ensure_ascii=False),
                     r.get('pwr_pads'), r.get('pwr_vias'), r.get('sec')), flush=True)
            json.dump(res, open(DET, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    tp = tv = 0
    print('\n%-18s %5s %5s %5s  %s' % ('board', '焊盘', '孔', '间距', '其它'))
    for b in sorted(res, key=lambda x: -((res[x] or {}).get('pwr_pads') or 0)):
        r = res[b] or {}
        if r.get('status') == 'SKIP':
            continue
        p = r.get('pwr_pads')
        if not p:
            continue
        tp += p or 0
        tv += r.get('pwr_vias') or 0
        c = dict(r.get('counts') or {})
        c.pop('Connection Error', None)
        print('%-18s %5s %5s %5s  %s' % (b, p, r.get('pwr_vias'),
                                         (r.get('counts') or {}).get('Clearance Error', 0),
                                         json.dumps(c, ensure_ascii=False)))
    print('\n合计 未连电源焊盘 %d；孤立电源孔 %d（不影响电气）' % (tp, tv))
    nfail = sum(1 for r in res.values() if (r or {}).get('status') == 'FAIL')
    print('Clearance!=0 的板：%d' % nfail)
    return 0


if __name__ == '__main__':
    with G.lock('pwr-audit', timeout=14400):
        raise SystemExit(main())
