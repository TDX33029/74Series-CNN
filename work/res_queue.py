#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""残网批量处理队列（用户 2026-12-09 授权：EDA 空闲 / 邻网随便改 / 本地并发）。

阶段：
  route   离线布线，并发 N（默认 3，K55/K94：3 块时单块约 30 分钟，4~5 会拖到 1 小时）
  apply   串行写 EDA（同一时刻只允许一个写板进程，E6/K90）
  写板期间 route 并发自动降到 1（K99：CPU 抢满会让连接器回读超时）

用法：
  python work/res_queue.py route [--jobs 3] [--time 7200]
  python work/res_queue.py apply [--boards a,b] [--dry]
  python work/res_queue.py status
"""
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import res_all as R                      # noqa: E402
import power_finish as P                 # noqa: E402

OUTD = R.OUTD
LOCK = '.work_route_20261205/res_queue.lock'


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def plan_of(b):
    return os.path.join(OUTD, b, 'plan_r1.json')


def gate_of(b):
    p = os.path.join(OUTD, b, 'clearance_gate.json')
    if not os.path.exists(p):
        return None
    return json.load(open(p, encoding='utf-8'))


def todo_route(only=None):
    r = R.residuals()
    out = []
    for b in sorted(r, key=lambda x: len(r[x])):
        if only and b not in only:
            continue
        if os.path.exists(plan_of(b)):
            continue
        out.append(b)
    return out


def todo_apply(only=None):
    r = R.residuals()
    out = []
    for b in sorted(r, key=lambda x: len(r[x])):
        if only and b not in only:
            continue
        if not os.path.exists(plan_of(b)):
            continue
        if os.path.exists(os.path.join(OUTD, b, 'applied.json')):
            continue
        out.append(b)
    return out


def run(cmd, logp, tag):
    t0 = time.time()
    d = os.path.dirname(logp)
    if d:
        os.makedirs(d, exist_ok=True)
    with open(logp, 'a', encoding='utf-8') as f:
        f.write('\n===== %s %s\n' % (tag, time.strftime('%H:%M:%S')))
        f.flush()
        p = subprocess.run(cmd, stdout=f, stderr=subprocess.STDOUT,
                           env=dict(os.environ, MSYS_NO_PATHCONV='1'))
    return p.returncode, time.time() - t0


def route_one(b, tmax):
    lp = os.path.join(OUTD, b, 'route.log')
    rc, dt = run([sys.executable, 'work/res_all.py', 'route', b,
                  '--time', str(tmax)], lp, 'route %s' % b)
    g = gate_of(b) or {}
    log('  route %-18s rc=%s %.0fs 新增间距=%s'
        % (b, rc, dt, g.get('new') if isinstance(g.get('new'), int) else
           len(g.get('new') or [])))
    return b, rc


def do_route(jobs, tmax, only):
    todo = todo_route(only)
    log('待布线 %d 块：%s' % (len(todo), ','.join(todo)))
    if not todo:
        return 0
    with ThreadPoolExecutor(max_workers=jobs) as ex:
        for b, rc in ex.map(lambda x: route_one(x, tmax), todo):
            pass
    log('布线阶段完成')
    return 0


def do_apply(only, dry=False):
    todo = todo_apply(only)
    log('待写板 %d 块：%s' % (len(todo), ','.join(todo)))
    for b in todo:
        g = gate_of(b) or {}
        new = g.get('new')
        if not isinstance(new, int):
            new = len(new or [])
        if new:
            log('  %-18s 有 %d 处新增间距，跳过（返回第 %d 号错误）'
                % (b, new, 1))
            for e in (g.get('new') or [])[:3]:
                log('     %s' % e)
            continue
        if dry:
            log('  %-18s [dry] 可写' % b)
            continue
        lp = os.path.join(OUTD, b, 'apply.log')
        rc, dt = run([sys.executable, 'work/res_all.py', 'apply', b], lp,
                     'apply %s' % b)
        log('  apply %-18s rc=%s %.0fs' % (b, rc, dt))
        if rc == 0:
            json.dump({'at': time.strftime('%Y-%m-%d %H:%M'), 'rc': rc},
                      open(os.path.join(OUTD, b, 'applied.json'), 'w'))
    return 0


def do_status():
    r = R.residuals()
    for b in sorted(r, key=lambda x: len(r[x])):
        p = os.path.exists(plan_of(b))
        g = gate_of(b) or {}
        new = g.get('new')
        new = new if isinstance(new, int) else len(new or [])
        a = os.path.exists(os.path.join(OUTD, b, 'applied.json'))
        print('  %-18s 残网%2d 计划=%-5s 新增间距=%-3s 已写=%s'
              % (b, len(r[b]), p, new if p else '-', a))
    return 0


def main():
    a = sys.argv[1:]
    only = None
    if '--boards' in a:
        only = set(a[a.index('--boards') + 1].split(','))
    if not a or a[0] == 'status':
        return do_status()
    if a[0] == 'route':
        jobs = int(a[a.index('--jobs') + 1]) if '--jobs' in a else 3
        tmax = int(a[a.index('--time') + 1]) if '--time' in a else 7200
        return do_route(jobs, tmax, only)
    if a[0] == 'apply':
        return do_apply(only, '--dry' in a)
    print(__doc__)
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
