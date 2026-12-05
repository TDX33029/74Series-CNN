#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""重算 plan_final 的硬错误数（去掉 F3 允许的 90° 拐角），并更新 route_summary。

usage: recount_errors.py [--only b1,b2] [--dry]
"""
import glob, json, os, subprocess, sys
sys.path.insert(0, '.work_b05r_route_20261202')
from route_board import verify, hard_errors      # noqa: E402

OUT = '.work_route_20261205/out'
DUMPS = '.work_route_20261205/dumps'
only = []
if '--only' in sys.argv:
    only = sys.argv[sys.argv.index('--only') + 1].split(',')
dry = '--dry' in sys.argv
for p in sorted(glob.glob(os.path.join(OUT, '*', 'route_summary.json'))):
    b = os.path.basename(os.path.dirname(p))
    if only and b not in only:
        continue
    d = json.load(open(p, encoding='utf-8'))
    if (d.get('errors') or 0) == 0:
        continue
    pf = os.path.join(OUT, b, 'plan_final.json')
    dump = os.path.join(DUMPS, b + '.json')
    n, errs, failed, note = verify(dump, pf, os.path.join(OUT, b, 'ver_recount.json'))
    print('%-18s 原 errors=%s -> 硬错误 %d, failed %d %s'
          % (b, d.get('errors'), n, len(failed), note), flush=True)
    if dry:
        continue
    d.update(errors=n, failed=len(failed), failed_nets=failed, error_list=errs[:20],
             soft_note=note)
    json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
