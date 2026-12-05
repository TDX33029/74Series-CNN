#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按优先级分批推进写板队列（唯一写者仍由 writer.py 的 pid 互斥保证）。

分批理由（F1/铺铜顺序）：
  第 1 批 `failed=0`：完整布通的板，写完即可进铺铜阶段（GND/+5V/+VLED）。
  第 2 批 `failed>0`：还留着难网（F2 允许），先写已有铜，等难网阶段再补。

每批之间自动重新扫描磁盘状态，所以中途崩了直接重跑本脚本即可续上
（`apply_all --skip-done` 会跳过已写完的板）。

usage: queue_write.py [--chunk 6] [--batch 1|2|all]
"""
import glob
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT = os.path.join(ROOT, '.work_route_20261205/out')
PIDF = os.path.join(ROOT, '.work_route_20261205/writer.pid')
MAXWAIT = 12 * 3600        # 等现有写板器退出的上限（写整批可能要几小时）
XL = {'B06A_CONV2_b2', 'B06A_CONV2_b5', 'B06A_CONV2_b8', 'B08A_FC1_b3',
      'B08A_FC1_b6', 'B08A_FC1_b7', 'B08A_FC1_b9', 'B09A_FC2_b2'}


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def scan():
    """返回 (完整板, 有难网板)。跳过的：已写完、被标 skip_reason、xlayer 未同步。"""
    full, hard = [], []
    for d in sorted(glob.glob(os.path.join(OUT, '*'))):
        b = os.path.basename(d)
        sp = os.path.join(d, 'route_summary.json')
        if not os.path.exists(sp):
            continue
        try:
            s = json.load(open(sp, encoding='utf-8'))
        except Exception:
            continue
        if s.get('errors') != 0:
            continue
        ap = os.path.join(d, 'apply_apply_summary.json')
        a = {}
        if os.path.exists(ap):
            try:
                a = json.load(open(ap, encoding='utf-8'))
                a = a if isinstance(a, dict) else {}
            except Exception:
                a = {}
        drc = a.get('drc')
        drc = drc if isinstance(drc, dict) else {}
        done = (drc.get('Clearance Error') == 0 and isinstance(a.get('tracks'), int))
        if done:
            continue
        sk = a.get('skip_reason') or ''
        if sk.startswith('xlayer_pending'):
            continue          # 必须先跑 xlayer_full.py（K100）
        if sk.startswith('layout_clearance'):
            continue          # 铜已写全，重写无益（K97/K98）
        (full if s.get('failed') == 0 else hard).append(b)
    return full, hard


def run_batch(boards, chunk):
    if not boards:
        log('本批无需写板')
        return 0
    log('本批 %d 块：%s' % (len(boards), ','.join(boards)))
    cmd = [sys.executable, os.path.join(ROOT, 'work/writer.py'),
           '--chunk', str(chunk), '--skip-done', '--only', ','.join(boards)]
    log(' '.join(cmd[1:]))
    p = subprocess.run(cmd, cwd=ROOT, env=dict(os.environ, MSYS_NO_PATHCONV='1'))
    # writer.py 在「已有写板器在跑」时返回 5（pid 互斥）。**绝不能当成写完了**：
    # 否则整批被静默跳过，队列一路跑空却报 QUEUE_DONE（2026-12-05 自查发现）。
    # 正确处置：等现有写板器退出后重试本批，最多等 MAXWAIT 分钟。
    if p.returncode == 5:
        log('writer 已被占用（pid 互斥），等现有写板器结束后重试本批')
        t0 = time.time()
        while time.time() - t0 < MAXWAIT:
            if not os.path.exists(PIDF):
                log('现有写板器已退出，重试本批')
                return run_batch(boards, chunk)
            time.sleep(30)
        log('!! 等满 %d 分钟仍被占用，放弃本批' % (MAXWAIT // 60))
    return p.returncode


def main():
    chunk = 6
    if '--chunk' in sys.argv:
        chunk = int(sys.argv[sys.argv.index('--chunk') + 1])
    batch = 'all'
    if '--batch' in sys.argv:
        batch = sys.argv[sys.argv.index('--batch') + 1]
    full, hard = scan()
    log('扫描：failed=0 共 %d 块，有难网 %d 块' % (len(full), len(hard)))
    if batch in ('1', 'all'):
        run_batch(full, chunk)
        full, hard = scan()
        log('第 1 批后：failed=0 剩 %d 块，有难网 %d 块' % (len(full), len(hard)))
    if batch in ('2', 'all'):
        run_batch(hard, chunk)
    log('QUEUE_DONE')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
