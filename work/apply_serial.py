#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""串行写板（简单可靠版）：**不做**任何 daemon 重启/焦点争抢，出问题就停下来报。

为什么另起一个：`apply_all.py` 有一套"失败→重启 daemon→重写"的看门狗，
在用户正在同一台机器的 EDA 里工作时会互相踩（重启把正在跑的调用全掐断，
下一次立刻又超时，形成风暴）。实测「daemon 健康 + 工程已打开」时
apply_plan 单块板 15s/块、完全正常，所以这里只做最朴素的事：

  1) 起跑前确认 daemon 健康、我们的窗口文档可读（不行就直接退出，等人处理）
  2) 同一工程内连续写多块板：project 只在第一块时 open 一次
  3) 每块板：apply_plan → 读 summary → 判定（Clearance=0 / 无未连信号网 / tracks≈计划线段）
  4) 任何硬失败（rc!=0 且铜没落地）→ 只记日志、跳过这块，**不重启 daemon**

usage: apply_serial.py B06A_CONV2 [--only b2,b5] [--chunk 15]
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT1 = os.path.join(ROOT, '.work_route_20261205/out')
AP = os.path.join(ROOT, '.work_b05r_route_20261202/apply_plan.py')
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
sys.path.insert(0, os.path.join(ROOT, 'work'))
import groups as G                                        # noqa: E402


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def jload(p):
    try:
        d = json.load(open(p, encoding='utf-8'))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('group')
    ap.add_argument('--only', default='')
    ap.add_argument('--chunk', type=int, default=15)
    ap.add_argument('--timeout', type=int, default=2400)
    a = ap.parse_args()
    g = a.group
    proj = G.proj_of(g)
    only = {x.strip().lstrip('b') for x in a.only.split(',') if x.strip()}
    if not G._doc_ready(60):
        log('!! 起跑前检查失败：daemon/文档不可读，退出（不重启任何东西）')
        return 3
    if proj not in G.current_projects():
        G.ensure_project(proj)
    boards = []
    for no in sorted(G.docs(g)):
        if only and str(no) not in only:
            continue
        b = '%s_b%d' % (g, no)
        od = os.path.join(OUT1, b)
        pf = os.path.join(od, 'plan_final.json')
        if not os.path.exists(pf):
            continue
        boards.append((no, b, od, pf))
    log('%s 待写 %d 块: %s' % (g, len(boards), [x[1] for x in boards]))
    ok_n = 0
    for no, b, od, pf in boards:
        doc = G.docs(g)[no]['pcb']
        s = jload(os.path.join(od, 'route_summary.json'))
        if s.get('errors') != 0:
            log('%s 跳过：plan errors=%s' % (b, s.get('errors')))
            continue
        plan_segs = sum(len(e.get('lines') or []) for e in json.load(open(pf, encoding='utf-8')))
        tag = os.path.join(od, 'apply')
        log('== %s 写板（计划线段 %d）' % (b, plan_segs))
        t0 = time.time()
        pr = subprocess.Popen([sys.executable, AP, 'auto', proj, doc, pf, str(a.chunk), tag],
                              stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                              encoding='utf-8', errors='replace', env=ENV)
        try:
            out, _ = pr.communicate(timeout=a.timeout)
        except subprocess.TimeoutExpired:
            subprocess.run(['taskkill', '/T', '/F', '/PID', str(pr.pid)], capture_output=True)
            out = 'TIMEOUT'
        dt = time.time() - t0
        d = jload(tag + '_apply_summary.json')
        drc = d.get('drc') if isinstance(d.get('drc'), dict) else {}
        nets = d.get('drc_nets') if isinstance(d.get('drc_nets'), dict) else {}
        tr = d.get('tracks')
        if isinstance(tr, str) and tr.strip().isdigit():
            tr = int(tr.strip())
        tr = tr if isinstance(tr, int) else None
        sig = sorted(n for n in nets if n and n not in G.POWER)
        clear = drc.get('Clearance Error', 0) if drc else None
        enough = bool(tr is not None and plan_segs and tr >= plan_segs * 0.95)
        ok = bool(tr is not None and clear == 0 and not sig and enough)
        log('   %.0fs tracks=%s/%d vias=%s drc=%s 未连信号网=%d %s'
            % (dt, tr, plan_segs, d.get('vias'), drc or '-', len(sig),
               'PASS' if ok else 'CHECK'))
        if sig:
            log('   未连信号网: %s' % sig[:6])
        if d.get('error'):
            log('   apply_plan error: %s' % str(d.get('error'))[:200])
        if not ok:
            # 必须留痕：2026-12-05 这里吞掉了子进程 stdout，9 块板 0 秒失败
            # 却看不到任何原因（只能靠手工重跑复现）。
            tail = [l for l in (out or '').strip().splitlines() if l.strip()][-12:]
            open(tag + '_serial_out.txt', 'w', encoding='utf-8').write(out or '')
            log('   apply_plan 输出末 12 行：\n      ' + '\n      '.join(tail))
        if ok:
            ok_n += 1
            continue
        # 硬失败：不重启 daemon，只判断是否还能继续
        if tr is None and not G._doc_ready(45):
            log('!! 文档已不可读，停止（等人处理，不做任何重启）')
            log('   （已写 %d 块）' % ok_n)
            return 4
    log('SERIALDONE %s：PASS %d / %d' % (g, ok_n, len(boards)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
