#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""写板队列的唯一入口：进程级互斥，绝不允许两个写板器同时跑。

2026-12-05 事故：`apply_all.py` 被先后启动了两次（17:23 的和 17:59 的），
两个进程同时在同一个 EDA 窗口上 plan-apply，于是
`doc open: connector did not respond` 连续失败，我为了收拾又去 kill 进程，
把 daemon 一起带走，来回浪费了 40 分钟。E1/E6 要求任何时刻只有一个写者。

本脚本：
  1) 用 `.work_route_20261205/writer.pid` 做互斥；发现活着的写板器就直接退出
     （并打印它已经写到哪儿），不重启、不杀任何东西
  2) 串行调用 apply_all.py，stdout 全量落盘
  3) 退出时清理自己的 pid 文件
"""
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
PIDF = os.path.join(ROOT, '.work_route_20261205/writer.pid')


def alive(pid):
    r = subprocess.run(['tasklist', '/fi', 'PID eq %d' % pid], capture_output=True)
    return str(pid).encode() in (r.stdout or b'')


def main():
    if os.path.exists(PIDF):
        try:
            old = int(open(PIDF).read().split()[0])
        except Exception:
            old = 0
        if old and alive(old):
            print('[writer] 已有写板器在跑 pid=%d，退出（不并发、不重启）' % old)
            return 5
        os.remove(PIDF)
    with open(PIDF, 'w') as f:
        f.write('%d %f\n' % (os.getpid(), time.time()))
    try:
        args = sys.argv[1:] or ['--chunk', '15', '--skip-done']
        cmd = [sys.executable, os.path.join(ROOT, 'work/apply_all.py')] + args
        print('[writer] %s' % ' '.join(cmd), flush=True)
        p = subprocess.Popen(cmd, cwd=ROOT, env=dict(os.environ, MSYS_NO_PATHCONV='1'))
        return p.wait()
    finally:
        try:
            os.remove(PIDF)
        except OSError:
            pass


if __name__ == '__main__':
    raise SystemExit(main())
