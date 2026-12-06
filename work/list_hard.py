#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""列出 failed >= N 的板，按 failed 降序（难网攻坚的候选队列）。"""
import glob
import json
import os
import sys

OUT = 'D:/Document/tempPrj/74Series-CNN/.work_route_20261205/out'


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 10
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
        if f >= n:
            rows.append((f, len(pj), b))
    rows.sort(reverse=True)
    print('%-20s %7s %6s' % ('板', 'failed', '网'))
    for f, cnt, b in rows:
        print('%-20s %7d %6d' % (b, f, cnt))
    print('共 %d 块 failed>=%d' % (len(rows), n))


if __name__ == '__main__':
    main()
