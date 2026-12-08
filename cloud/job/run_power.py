#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""云端电源缝合规划（纯离线，不碰 EDA）。

输入：每块板一份 `dump_clean.json`（含铜/焊盘）+ 一份 `drc.json`（取未连电源脚）
输出：`out/<board>.json` = 新增的短线+过孔计划（不含板上已有电源铜；
      本地写入前会用 `existing_power()` 合并，plan-apply 是整网替换语义）。

用法：
  python3 run_power.py --dir dumps --drc drc --out out_power --workers 15 --radius 520
  python3 run_power.py --dir dumps --drc drc --out out_power --boards B06A_CONV2_b2
"""
import argparse
import glob
import json
import os
import sys
import time
import traceback

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
sys.path.insert(0, os.path.join(HERE, 'lib'))

import power_plan as P  # noqa: E402


def one(job):
    board, dump, drc, outdir, radius = job
    t0 = time.time()
    try:
        targets = P.parse_drc(drc)
        if not targets:
            rec = {'board': board, 'targets': 0, 'done': 0, 'miss': 0,
                   'plans': [], 'miss_pads': [], 'sec': 0}
        else:
            plan, done, miss, dropped = P.plan_bfs(dump, targets, radius_mil=radius)
            lp, ld, lm = P.plan_links(dump, miss,
                                      set(s for (_n, s, _v) in done),
                                      radius_mil=radius)
            merged = {}
            for e in list(plan or []) + list(lp or []):
                net = e.get('net')
                if not net:
                    continue
                b = merged.setdefault(net, {'net': net,
                                            'width': e.get('width', 6.0),
                                            'lines': [], 'vias': []})
                b['lines'] += e.get('lines') or []
                b['vias'] += e.get('vias') or []
            rec = {'board': board, 'targets': len(targets),
                   'done': len(done) + len(ld),
                   'miss': len(lm), 'dropped': len(dropped),
                   'plans': list(merged.values()),
                   'done_pads': [x[1] for x in (list(done) + list(ld))],
                   'miss_pads': lm,
                   'sec': int(time.time() - t0)}
        with open(os.path.join(outdir, board + '.json'), 'w', encoding='utf-8') as f:
            json.dump(rec, f, ensure_ascii=False)
        return board, rec['done'], rec['miss']
    except Exception as e:
        return board, -1, '%s: %s' % (type(e).__name__, e)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--dir', required=True, help='dump_clean_*.json 目录（文件名=<board>.json）')
    ap.add_argument('--drc', required=True, help='drc json 目录（文件名=<board>.json）')
    ap.add_argument('--out', required=True)
    ap.add_argument('--workers', type=int, default=15)
    ap.add_argument('--radius', type=int, default=520)
    ap.add_argument('--boards', default='')
    a = ap.parse_args()

    os.makedirs(a.out, exist_ok=True)
    want = {x.strip() for x in a.boards.split(',') if x.strip()}
    jobs = []
    for p in sorted(glob.glob(os.path.join(a.dir, '*.json'))):
        b = os.path.basename(p)[:-5]
        if want and b not in want:
            continue
        d = os.path.join(a.drc, b + '.json')
        if not os.path.exists(d):
            print('SKIP %-18s no drc' % b, flush=True)
            continue
        jobs.append((b, p, d, a.out, a.radius))
    print('电源规划 %d 块，并发 %d，半径 %d' % (len(jobs), a.workers, a.radius), flush=True)

    if a.workers <= 1:
        for j in jobs:
            print(one(j), flush=True)
    else:
        import multiprocessing as mp
        with mp.Pool(a.workers) as pool:
            for r in pool.imap_unordered(one, jobs):
                print(r, flush=True)
    print('POWER_PLAN_DONE', flush=True)


if __name__ == '__main__':
    main()
