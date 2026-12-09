#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""等 EDA 连接器恢复可读（不改任何东西，也不切文档）。

探针用**当前前台那块板**（B12-1，也是用户正在看的板）做 `pcb list --doc`：
成功即说明连接器的读路径恢复，可以继续写。每 60s 一次，最长 --hours 小时。

usage: wait_eda.py [--hours 3] [--board B12-1_HOSTIO]
"""
import json
import os
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import power_finish as P                    # noqa: E402


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def probe(board):
    try:
        w = P.window()
        if not w:
            return False, 'no window'
        proj, pcb = P.resolve(board)
        rc, so = P.call(['pcb', 'list', '--doc', pcb, '--project', proj,
                         '--window', w], 120)
        d = P.jl(so) or {}
        n = len((d.get('result') or {}).get('components') or [])
        return (n > 0), ('comps=%d' % n if n else (so or '')[-90:].replace('\n', ' '))
    except Exception as e:
        return False, str(e)[:90]


def main():
    a = sys.argv[1:]
    hours = float(a[a.index('--hours') + 1]) if '--hours' in a else 3.0
    board = a[a.index('--board') + 1] if '--board' in a else 'B12-1_HOSTIO'
    t0 = time.time()
    while time.time() - t0 < hours * 3600:
        ok, why = probe(board)
        if ok:
            log('EDA 可读（%s），继续' % why)
            return 0
        log('EDA 仍不可读：%s' % why)
        time.sleep(60)
    log('等待超时')
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
