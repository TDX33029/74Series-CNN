#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全批未布通网总账（A3 的进度指标）。"""
import glob
import json
import os

OUT = 'D:/Document/tempPrj/74Series-CNN/.work_route_20261205/out'


def main():
    tot = nf = boards = 0
    rows = []
    for d in sorted(glob.glob(os.path.join(OUT, '*'))):
        if not os.path.isdir(d):
            continue
        b = os.path.basename(d.rstrip('/\\'))
        pf = os.path.join(d, 'plan_final.json')
        if not os.path.exists(pf):
            continue
        try:
            pj = json.load(open(pf, encoding='utf-8'))
        except Exception:
            continue
        if not isinstance(pj, list):
            continue
        f = sum(1 for e in pj if e.get('failed'))
        boards += 1
        tot += len(pj)
        nf += f
        if f:
            rows.append((f, b, len(pj)))
    rows.sort(reverse=True)
    print('有计划的板 %d 块，网合计 %d，未布通合计 %d (%.1f%%)'
          % (boards, tot, nf, 100.0 * nf / tot if tot else 0))
    print('有 failed 的板 %d 块：' % len(rows))
    for f, b, n in rows:
        print('   %-20s failed=%-3d / %d' % (b, f, n))


if __name__ == '__main__':
    main()
