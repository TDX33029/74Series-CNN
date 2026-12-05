#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""并发离线布线调度（带看门狗）。

  * 每个 dump = 一块板，输出到 .work_route_20261205/out/<组>_bN/
  * 并发 N（默认 5，留核给 EDA；K55）
  * 看门狗：子进程日志 20 分钟不增长 → 杀掉，重试一次（最多 2 次），仍不动则标记 stalled
  * 完成后统计 route_summary.json 的 errors/failed

usage: route_all.py [N] [--groups B06A,B07A] [--time 7200] [--rounds 3]
                     [--only B06A_CONV2_b3,B07A_POOL2_b1]
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
OUT = os.path.join(ROOT, '.work_route_20261205/out')
LOGS = os.path.join(ROOT, '.work_route_20261205/logs')
ROUTER = os.path.join(ROOT, '.work_b05r_route_20261202/route_board.py')
# K57：ASTAR_W=2.0 比默认 1.35 快 6.6 倍（3514mil 长边 22~41s → 4~6s），
# 这批板每板 116~260 条连接器边，用 1.35 连 pass0 都跑不完预算。
ENV = dict(os.environ, MSYS_NO_PATHCONV='1', ROUTE_W='2.0', ROUTE_ORDER='short')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def inflight():
    """正在被任何进程布线的板名（防止重启调度器时重复派发）。"""
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-Command',
                            "Get-CimInstance Win32_Process -Filter \"Name='python.exe'\""
                            " | Where-Object { $_.CommandLine -match 'route_board' }"
                            " | ForEach-Object { $_.CommandLine }"],
                           capture_output=True, text=True, encoding='utf-8',
                           errors='replace', timeout=120)
        txt = r.stdout or ''
    except Exception:
        return set()
    busy = set()
    for line in txt.splitlines():
        for tok in line.replace(chr(92), '/').split():
            if 'route_board.py' in tok:
                continue
            parts = [x for x in tok.split('/') if x]
            if len(parts) >= 2 and parts[-2] == 'out':
                busy.add(parts[-1])
    return busy


def boards(groups, only):
    busy = inflight()
    out = []
    for p in sorted(glob.glob(os.path.join(DUMPS, '*_b*.json'))):
        b = os.path.basename(p)[:-5]
        if b.endswith('_index') or '.capture' in b:
            continue                       # dump 的 .capture 旁车不是板
        g = b.rsplit('_b', 1)[0]
        if groups and not any(g.startswith(x) for x in groups):
            continue
        if only and b not in only:
            continue
        od = os.path.join(OUT, b)
        if os.path.exists(os.path.join(od, 'plan_final.json')):
            continue
        if b in busy:
            continue
        out.append((b, p, od, os.path.join(LOGS, b + '.log')))
    return out


def cpu_stamp(pid):
    """进程累计 CPU（100ns 单位）。看门狗必须看 CPU，不能只看日志。
    2026-12-05 实测：iter 阶段一颗网 8M 扩展要几分钟，日志可以 40 分钟不增长，
    按日志 mtime 判卡死会把正在算的板全部杀掉（B06A_b3/B09A_b3/b4/b5 就这么丢的）。"""
    try:
        r = subprocess.run(['powershell', '-NoProfile', '-Command',
                            "(Get-CimInstance Win32_Process -Filter \"ProcessId=%d\")"
                            " | ForEach-Object { $_.KernelModeTime + $_.UserModeTime }" % pid],
                           capture_output=True, text=True, timeout=60)
        v = (r.stdout or '').strip().split()
        return int(v[0]) if v else None
    except Exception:
        return None


def alive_stalled(logpath, limit=1200):
    if not os.path.exists(logpath):
        return False
    return (time.time() - os.path.getmtime(logpath)) > limit


def launch(b, dump, od, logpath, tsec, rounds):
    os.makedirs(od, exist_ok=True)
    os.makedirs(LOGS, exist_ok=True)
    fh = open(logpath, 'a', encoding='utf-8')
    fh.write('\n--- launch %s budget=%d\n' % (time.strftime('%H:%M:%S'), tsec))
    fh.flush()
    return subprocess.Popen([sys.executable, '-u', ROUTER, dump, od, '--step', '10',
                             '--time', str(tsec), '--rounds', str(rounds)],
                            stdout=fh, stderr=subprocess.STDOUT, env=ENV)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('n', nargs='?', type=int, default=5)
    ap.add_argument('--groups', default='')
    ap.add_argument('--only', default='')
    ap.add_argument('--time', type=int, default=7200)
    ap.add_argument('--rounds', type=int, default=3)
    ap.add_argument('--stall', type=int, default=1200,
                    help='日志多少秒无输出判定为卡死（长边板 pass0 20 条边可能 >20min）')
    a = ap.parse_args()
    groups = [x for x in a.groups.split(',') if x]
    only = {x for x in a.only.split(',') if x}
    pend = boards(groups, only)
    log('待布 %d 块，并发 %d（会持续捡新到的 dump，直到 DUMP_ALL_DONE）' % (len(pend), a.n))
    running, retried, stalled = {}, {}, set()
    cpu = {}
    seen = {x[0] for x in pend}
    while True:
        # 持续捡新 dump（dump 与布线是并行的：dump 占 EDA，布线吃 CPU）
        for x in boards(groups, only):
            if x[0] not in seen:
                seen.add(x[0])
                pend.append(x)
                log('新 dump 入队 %s' % x[0])
        for key, p in list(running.items()):
            proc, logpath, b = p
            if proc.poll() is not None:
                log('%s 结束 rc=%s' % (b, proc.returncode))
                running.pop(key)
                continue
            # 判卡死：日志 20 分钟没长 且 CPU 也 10 分钟没涨（两个都满足才算死）
            if alive_stalled(logpath, a.stall):
                now = cpu_stamp(proc.pid)
                prev = cpu.get(b)
                if prev is not None and now is not None and now - prev < 200:
                    n = retried.get(b, 0)
                    log('!! 看门狗：%s 日志无输出且 CPU 停滞，杀掉重试 (%d)' % (b, n))
                    proc.kill()
                    running.pop(key)
                    if n < 2:
                        retried[b] = n + 1
                        pend.append(next(x for x in boards(groups, only) if x[0] == b))
                    else:
                        stalled.add(b)
                else:
                    cpu[b] = now
        while len(running) < a.n and pend:
            b, dump, od, logpath = pend.pop(0)
            if b in stalled:
                continue
            pr = launch(b, dump, od, logpath, a.time, a.rounds)
            running[b] = (pr, logpath, b)
            cpu[b] = cpu_stamp(pr.pid)
            log('启动 %s' % b)
        if not pend and not running:
            if os.path.exists(os.path.join(os.path.dirname(OUT), 'DUMP_ALL_DONE')):
                break
            time.sleep(30)
            continue
        time.sleep(20)
    # 汇总
    rows = []
    for p in sorted(glob.glob(os.path.join(OUT, '*', 'route_summary.json'))):
        d = json.load(open(p, encoding='utf-8'))
        rows.append((os.path.basename(os.path.dirname(p)), d.get('errors'),
                     d.get('failed'), d.get('nets'), d.get('segs'), d.get('vias')))
    for r in rows:
        log('  %-18s errors=%s failed=%s nets=%s segs=%s vias=%s' % r)
    log('stalled: %s' % sorted(stalled))
    log('ROUTEDONE')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
