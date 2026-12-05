#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""布线进度与成功率汇总（读 route_summary.json）。"""
import glob, json, os, sys
OUT = 'D:/Document/tempPrj/74Series-CNN/.work_route_20261205/out'
rows = []
for p in sorted(glob.glob(os.path.join(OUT, '*', 'route_summary.json'))):
    b = os.path.basename(os.path.dirname(p))
    d = json.load(open(p, encoding='utf-8'))
    n, f = d.get('nets') or 0, d.get('failed') or 0
    tot = n + f
    rows.append((b, d.get('errors'), n, f, (100.0 * n / tot) if tot else 0))
for r in rows:
    print('%-18s errors=%-2s 通 %3d 废 %3d  成功率 %5.1f%%' % r)
if rows:
    N = sum(r[2] for r in rows); F = sum(r[3] for r in rows)
    print('--- 合计 %d 板：通 %d 废 %d，总成功率 %.1f%%' % (len(rows), N, F, 100.0 * N / (N + F)))
