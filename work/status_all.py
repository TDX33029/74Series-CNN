#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全批状态总表：网数 / failed / route_summary.errors / 是否已写 / DRC。"""
import glob
import json
import os

OUT = 'D:/Document/tempPrj/74Series-CNN/.work_route_20261205/out'


def jf(p):
    if not os.path.exists(p):
        return None
    try:
        return json.load(open(p, encoding='utf-8'))
    except Exception:
        return None


def main():
    rows = []
    for d in sorted(glob.glob(os.path.join(OUT, '*'))):
        if not os.path.isdir(d):
            continue
        b = os.path.basename(d.rstrip('/\\'))
        pj = jf(os.path.join(d, 'plan_final.json'))
        a = jf(os.path.join(d, 'apply_apply_summary.json'))
        r = jf(os.path.join(d, 'route_summary.json'))
        pj = pj if isinstance(pj, list) else None
        a = a if isinstance(a, dict) else None
        r = r if isinstance(r, dict) else None
        f = sum(1 for e in pj if e.get('failed')) if pj else None
        segs = sum(len(e.get('lines') or []) for e in pj) if pj else 0
        rows.append({'b': b, 'nets': len(pj) if pj else 0, 'segs': segs, 'f': f,
                     'rs_err': r.get('errors') if r else None,
                     'written': bool(a),
                     'skip': (a or {}).get('skip_reason'),
                     'drc': (a or {}).get('drc')})
    print('%-20s %5s %6s %6s %7s %4s  %s'
          % ('板', '网', '段', 'failed', 'rs.err', '已写', 'skip / Clearance'))
    print('-' * 100)
    n_ok = n_no = n_clr = 0
    for t in rows:
        drc = t['drc'] if isinstance(t['drc'], dict) else {}
        cl = drc.get('Clearance Error')
        if t['written'] and isinstance(cl, int) and cl == 0:
            n_ok += 1
        elif t['written'] and isinstance(cl, int) and cl > 0:
            n_clr += 1
        elif not t['written']:
            n_no += 1
        print('%-20s %5d %6d %6s %7s %4s  clr=%-4s %s'
              % (t['b'], t['nets'], t['segs'], t['f'], t['rs_err'],
                 'Y' if t['written'] else '.',
                 cl if cl is not None else '-', (t['skip'] or '')[:34]))
    print('-' * 100)
    print('已写且 Clearance=0: %d   已写但有 Clearance: %d   未写: %d   合计 %d'
          % (n_ok, n_clr, n_no, len(rows)))
    un = [t['b'] for t in rows if not t['written']]
    if un:
        print('\n未写的板 %d 块:' % len(un))
        for i in range(0, len(un), 4):
            print('   ' + '  '.join('%-20s' % x for x in un[i:i + 4]))


if __name__ == '__main__':
    main()
