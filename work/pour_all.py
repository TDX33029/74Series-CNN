#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""铺铜（任务 4）：GND/+5V/+VLED 按固定层铺，孤岛用过孔连通。

前提：该板信号布线已验收（apply 记录 Clearance=0）。
顺序：pour-fit L1 GND → BOM → OTM → … → pour-rebuild → save/reload → DRC。
直接复用 .work_b05r_route_20261202/pour_board.py（已实现上述顺序）。

usage: pour_all.py [--groups B05A] [--only B06A_CONV2_b3] [--dry]
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT = os.path.join(ROOT, '.work_route_20261205/out')
POURDIR = os.path.join(ROOT, '.work_route_20261205/pour')
PB = os.path.join(ROOT, '.work_b05r_route_20261202/pour_board.py')
WRITER_PID = os.path.join(ROOT, '.work_route_20261205/writer.pid')
sys.path.insert(0, os.path.join(ROOT, 'work'))
import groups as G                                   # noqa: E402


def wait_writer_idle(maxwait=12 * 3600):
    """铺铜与写板**都占 EDA**，必须串行（E1/E6，用户 2026-12-06 明确要求）。

    `writer.pid` 存在 ⇒ 写板器在跑；等它退出再开始铺铜，绝不并发抢 EDA。
    等待期间不碰 EDA、只 sleep，代价为零。
    """
    if not os.path.exists(WRITER_PID):
        return True
    log('写板队列在跑（writer.pid 存在），等它结束再铺铜（不抢 EDA）')
    t0 = time.time()
    while os.path.exists(WRITER_PID):
        if time.time() - t0 > maxwait:
            log('!! 等满 %d 小时仍占用，放弃本轮铺铜' % (maxwait // 3600))
            return False
        time.sleep(60)
    log('写板队列已结束，开始铺铜')
    return True


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--groups', default='')
    ap.add_argument('--only', default='')
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    groups = [x for x in a.groups.split(',') if x]
    only = {x for x in a.only.split(',') if x}
    # 与写板串行：写板队列还在跑就等，不抢 EDA（用户 2026-12-06 明确要求）
    if not a.dry and not wait_writer_idle():
        return 1
    # 可铺铜名单直接从每块板自己的 apply_apply_summary.json 判（tracks 非空 +
    # 无 Clearance Error），不依赖 apply_report.json —— 多轮写板会覆盖那份汇总。
    ok_boards = []
    for sp in sorted(glob.glob(os.path.join(ROOT, '.work_route_20261205/out/*/apply_apply_summary.json'))):
        b = os.path.basename(os.path.dirname(sp))
        if '.bad_sliver' in b:
            continue
        try:
            d = json.load(open(sp, encoding='utf-8'))
        except Exception:
            continue
        drc = d.get('drc') or {}
        if d.get('tracks') and isinstance(drc, dict) and drc.get('Clearance Error', 0) == 0:
            ok_boards.append(b)
    log('可铺铜板 %d: %s' % (len(ok_boards), ok_boards))
    os.makedirs(POURDIR, exist_ok=True)
    res = []
    # pour_board.py 自己取 edalock，外层不能再持锁（会死锁）
    if True:
        for b in ok_boards:
            if groups and not any(b.startswith(g) for g in groups):
                continue
            if only and b not in only:
                continue
            g, no = b.rsplit('_b', 1)
            proj = G.proj_of(g)
            doc = G.docs(g)[int(no)]['pcb']
            od = os.path.join(POURDIR, b)
            os.makedirs(od, exist_ok=True)
            if a.dry:
                log('%s -> %s (dry)' % (b, od))
                continue
            G.ensure_project(proj)
            t0 = time.time()
            r = subprocess.run([sys.executable, PB, doc, od, '--project', proj],
                               capture_output=True, text=True, encoding='utf-8',
                               errors='replace',
                               env=dict(os.environ, MSYS_NO_PATHCONV='1'),
                               timeout=7200)
            s = os.path.join(od, 'pour_summary.json')
            d = json.load(open(s, encoding='utf-8')) if os.path.exists(s) else {}
            drc = d.get('drc') or {}
            nets = d.get('drc_nets') or {}
            log('%s %.0fs rc=%d drc=%s' % (b, time.time() - t0, r.returncode, drc))
            res.append({'board': b, 'rc': r.returncode, 'drc': drc, 'nets': nets,
                        'pours': d.get('pours'), 'tail': (r.stdout or '')[-300:]})
    json.dump(res, open(os.path.join(ROOT, '.work_route_20261205/pour_report.json'), 'w',
                        encoding='utf-8'), ensure_ascii=False, indent=1)
    log('POURDONE %d 板' % len(res))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
