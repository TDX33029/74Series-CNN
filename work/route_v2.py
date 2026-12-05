#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2 布线队列：重布「失败网多」的板。

模型参数（2026-12-05 纠正，见 AGENTS.md K88）：
  ROUTE_W=2.0 / ROUTE_ORDER=short / ROUTE_VIA_PAD_INFLATE=18
  * 18 是真实规则下限（VIA_R 12.01 + PAD_CLR 5.98 = 17.99），router_v18 会把它钳住；
  * 旧注释写的 13 从来没被读过（当时是硬编码 30），而且 13 本身违法。
  * 真正带来收益的是 ROUTE_W=2.0 + ROUTE_ORDER=short + 7200s 预算。

为什么不直接覆盖 out/<板>：现在还有写板批处理在读 out/<板>/plan_final.json，
覆盖会撕到半成品。所以输出到 out_v2/<板>/，跑完验收后再由 promote 步骤安装。

判据（都不许省）：
  * route_summary.errors == 0（间距错误必须 0，90° 拐角按 F3 不算）
  * failed 数必须比 v1 少，才值得重写这块板
  * 安装前必须 verify_plan 复算，且 promote 只改 plan_final.json（有备份）

usage: route_v2.py [N] [--boards a,b,c] [--time 7200]
"""
import glob
import json
import os
import shutil
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
OUT1 = os.path.join(ROOT, '.work_route_20261205/out')
OUT2 = os.path.join(ROOT, '.work_route_20261205/out_v2')
LOGS = os.path.join(ROOT, '.work_route_20261205/logs_v2')
ROUTER = os.path.join(ROOT, '.work_b05r_route_20261202/route_board.py')
# K83：真实规则要求焊盘↔过孔 5.98，过孔半径 6 ⇒ 13 就够；
# 旧值 30 把 DIP 焊盘之间的换层逃逸全堵死（B06A_b2 70 个失败网的主因之一）。
ENV = dict(os.environ, MSYS_NO_PATHCONV='1', ROUTE_W='2.0', ROUTE_ORDER='short',
           ROUTE_VIA_PAD_INFLATE='18')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def fails(board):
    p = os.path.join(OUT1, board, 'route_summary.json')
    if not os.path.exists(p):
        return None
    d = json.load(open(p, encoding='utf-8'))
    return d.get('failed')


def cpu_stamp(pid):
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-Command',
                            "(Get-CimInstance Win32_Process -Filter \"ProcessId=%d\")"
                            " | ForEach-Object { $_.KernelModeTime + $_.UserModeTime }" % pid],
                           capture_output=True, text=True, timeout=60)
        v = (r.stdout or '').strip().split()
        return int(v[0]) if v else None
    except Exception:
        return None


def main():
    n = int(sys.argv[1]) if len(sys.argv) > 1 and sys.argv[1].isdigit() else 2
    boards = None
    tsec = 7200
    a = sys.argv[1:]
    for i, x in enumerate(a):
        if x == '--boards' and i + 1 < len(a):
            boards = [y for y in a[i + 1].split(',') if y]
        if x == '--time' and i + 1 < len(a):
            tsec = int(a[i + 1])
    todo = []
    for p in sorted(glob.glob(os.path.join(OUT1, '*', 'plan_final.json'))):
        b = os.path.basename(os.path.dirname(p))
        if boards and b not in boards:
            continue
        if os.path.exists(os.path.join(OUT2, b, 'plan_final.json')):
            continue
        f = fails(b)
        if f is None:
            continue
        todo.append((f, b))
    todo.sort(reverse=True)          # 失败最多的先布
    log('v2 队列 %d 块（VIA_PAD_INFLATE=18，合法下限）: %s'
        % (len(todo), ['%s(%d)' % (b, f) for f, b in todo[:8]]))
    os.makedirs(LOGS, exist_ok=True)
    running, cpu, retried, stalled = {}, {}, {}, set()
    while todo or running:
        for key, p in list(running.items()):
            proc, b, logp = p
            if proc.poll() is not None:
                log('  %s 结束 rc=%s' % (b, proc.returncode))
                running.pop(key)
                continue
            if time.time() - os.path.getmtime(logp) > 2400:
                now = cpu_stamp(proc.pid)
                if cpu.get(b) is not None and now is not None and now - cpu[b] < 200:
                    log('  !! %s 日志与 CPU 双停滞，杀掉重试' % b)
                    proc.kill()
                    running.pop(key)
                    if retried.get(b, 0) < 1:
                        retried[b] = retried.get(b, 0) + 1
                        todo.append((fails(b) or 0, b))
                    else:
                        stalled.add(b)
                else:
                    cpu[b] = now
        while len(running) < n and todo:
            f, b = todo.pop(0)
            if b in stalled:
                continue
            od = os.path.join(OUT2, b)
            os.makedirs(od, exist_ok=True)
            logp = os.path.join(LOGS, b + '.log')
            fh = open(logp, 'a', encoding='utf-8')
            fh.write('\n--- v2 launch %s\n' % time.strftime('%H:%M:%S'))
            fh.flush()
            pr = subprocess.Popen([sys.executable, '-u', ROUTER,
                                   os.path.join(DUMPS, b + '.json'), od,
                                   '--step', '10', '--time', str(tsec), '--rounds', '3'],
                                  stdout=fh, stderr=subprocess.STDOUT, env=ENV)
            running[b] = (pr, b, logp)
            cpu[b] = cpu_stamp(pr.pid)
            log('  启动 %s（v1 失败 %d）' % (b, f))
        time.sleep(15)
    # 汇总
    rows = []
    for p in sorted(glob.glob(os.path.join(OUT2, '*', 'route_summary.json'))):
        b = os.path.basename(os.path.dirname(p))
        d = json.load(open(p, encoding='utf-8'))
        rows.append((b, fails(b), d.get('failed'), d.get('errors')))
    log('%-18s %6s %6s %7s' % ('board', 'v1', 'v2', 'errors'))
    for r in rows:
        log('%-18s %6s %6s %7s' % r)
    log('V2DONE')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
