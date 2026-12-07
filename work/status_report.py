# -*- coding: utf-8 -*-
"""全批状态汇总：残网、铜、DRC、铺铜。

usage: status_report.py [--json]
"""
import json
import os
import sys

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT = os.path.join(ROOT, '.work_route_20261205/out')


def jl(p):
    s = open(p, encoding='utf-8').read()
    i = min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def counts(drc):
    if isinstance(drc.get('counts'), dict):
        return drc['counts']
    c = {}

    def walk(n):
        if isinstance(n, dict):
            if isinstance(n.get('errorType'), str):
                c[n['errorType']] = c.get(n['errorType'], 0) + 1
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(drc.get('result') or drc)
    return c


def main():
    rows = []
    for b in sorted(os.listdir(OUT)):
        d = os.path.join(OUT, b)
        if not os.path.isdir(d):
            continue
        pf = os.path.join(d, 'plan_final.json')
        if not os.path.exists(pf):
            continue
        plan = jl(pf)
        failed = sum(1 for e in plan if e.get('failed'))
        nets = len([e for e in plan if e.get('net')])
        segs = sum(len(e.get('lines') or []) for e in plan)
        sm = {}
        sp = os.path.join(d, 'apply_apply_summary.json')
        if os.path.exists(sp):
            try:
                sm = jl(sp)
            except Exception:
                sm = {}
        drc = {}
        dp = os.path.join(d, 'apply_drc.json')
        if os.path.exists(dp):
            try:
                drc = counts(jl(dp))
            except Exception:
                drc = {}
        rows.append({'board': b, 'nets': nets, 'failed': failed, 'segs': segs,
                     'written': bool(sm.get('tracks')), 'tracks': sm.get('tracks'),
                     'vias': sm.get('vias'), 'pours': sm.get('pours'),
                     'clearance': drc.get('Clearance Error', 0),
                     'conn': drc.get('Connection Error', drc.get('No Connection', 0))})
    if '--json' in sys.argv:
        json.dump(rows, open(os.path.join(ROOT, '.work_route_20261205/status.json'), 'w',
                             encoding='utf-8'), ensure_ascii=False, indent=1)
        return 0
    print('%-20s %4s %6s %7s %8s %9s %9s %s'
          % ('板', '网', '残网', '段', '写入段', 'Clearance', '未连', '铺铜'))
    for r in rows:
        print('%-20s %4d %6d %7d %8s %9d %9d %s'
              % (r['board'], r['nets'], r['failed'], r['segs'],
                 r['tracks'] if r['tracks'] is not None else '-',
                 r['clearance'], r['conn'], r['pours']))
    tot = sum(r['failed'] for r in rows)
    sig = sum(r['nets'] - r['failed'] for r in rows)
    print('\n合计：板 %d，网 %d，布通 %d (%.1f%%)，残网 %d'
          % (len(rows), sum(r['nets'] for r in rows), sig,
             100.0 * sig / max(1, sum(r['nets'] for r in rows)), tot))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
