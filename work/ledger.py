#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全批三段式总账：完工 / 已写待铺铜 / 未写。"""
import glob
import json
import os

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT = os.path.join(ROOT, '.work_route_20261205/out')
POUR = os.path.join(ROOT, '.work_route_20261205/pour')


def main():
    done, writ, unw = [], [], []
    for d in sorted(glob.glob(os.path.join(OUT, '*'))):
        if not os.path.isdir(d):
            continue
        b = os.path.basename(d.rstrip('/\\'))
        pf = os.path.join(d, 'plan_final.json')
        ap = os.path.join(d, 'apply_apply_summary.json')
        po = os.path.join(POUR, b, 'pour_summary.json')
        pj = None
        a = None
        pm = None
        try:
            if os.path.exists(pf):
                pj = json.load(open(pf, encoding='utf-8'))
            if os.path.exists(ap):
                a = json.load(open(ap, encoding='utf-8'))
            if os.path.exists(po):
                pm = json.load(open(po, encoding='utf-8'))
        except Exception:
            pass
        f = sum(1 for e in pj if e.get('failed')) if isinstance(pj, list) else None
        if isinstance(pm, dict) and pm.get('ok'):
            done.append((b, f))
        elif isinstance(a, dict) and isinstance(a.get('tracks'), int):
            writ.append((b, f))
        else:
            unw.append((b, f))
    print('✅ 完工（布线 + 6 层铺铜 PASS）: %d 块' % len(done))
    for i in range(0, len(done), 3):
        print('   ' + '  '.join('%-20s f=%-3s' % t for t in done[i:i + 3]))
    print()
    print('🔧 已写铜、待铺铜: %d 块' % len(writ))
    for b, f in writ:
        print('   %-20s failed=%s' % (b, f))
    print()
    print('⏳ 未写: %d 块' % len(unw))
    for b, f in unw:
        print('   %-20s failed=%s' % (b, f))
    tot = len(done) + len(writ) + len(unw)
    print()
    print('合计 %d 块板' % tot)


if __name__ == '__main__':
    main()
