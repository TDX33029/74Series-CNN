#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R_CONV1 残网重布（离线，不碰 EDA）。

拿现场 dump 当障碍，用旧计划当 seed，只重布计划里 failed 的那几个网。
判据（K181）：新结果必须**先跟旧计划比未布通网数**，更差就不安装。

usage: python work/b04r_sig.py <board> [--time 7200] [--rip-max 16]
  board ∈ B04R_CONV1-2 / B04R_CONV1-8
产物：.work_route_20261205/out_fix/<board>/{seed,plan_r1,ver_r1}.json
"""
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
ROUTER = '.work_b04r_route_20261202/scripts/router_neg18.py'
VERIFY = '.work_b04r_route_20261202/scripts/verify_plan.py'
SEED = {
    'B04R_CONV1-2': ('.work_b04r_all_20261202/plan_b2_final4.json',
                     '.work_route_20261205/dumps/B04R_CONV1-2.json'),
    'B04R_CONV1-8': ('.work_b04r_all_20261202/plan_b8_norm.json',
                     '.work_route_20261205/dumps/B04R_CONV1-8.json'),
}


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def main():
    a = sys.argv[1:]
    board = a[0]
    tmax = int(a[a.index('--time') + 1]) if '--time' in a else 7200
    rip = a[a.index('--rip-max') + 1] if '--rip-max' in a else '16'
    old_p, dump_p = SEED[board]
    out = os.path.join(ROOT, '.work_route_20261205/out_fix', board)
    os.makedirs(out, exist_ok=True)

    old = json.load(open(old_p, encoding='utf-8'))
    pend = sorted({e['net'] for e in old if e.get('failed')})
    log('%s 旧计划 %d 网，待重布 %d 网' % (board, len(old), len(pend)))
    if not pend:
        log('没有残网，退出'); return 0
    seed = [dict(e, lines=[], vias=[], failed=True) if e['net'] in pend else e for e in old]
    sp = os.path.join(out, 'seed.json')
    json.dump(seed, open(sp, 'w', encoding='utf-8'), ensure_ascii=False)

    env = dict(os.environ, MSYS_NO_PATHCONV='1', ROUTE_W='2.0', ROUTE_ORDER='short',
               ROUTE_VIA_PAD_INFLATE='18', ROUTE_STEP='10',
               ROUTE_MAX_EXPAND='8000000')
    log('启动 router_neg18（%d 网，%ss，rip-max %s）' % (len(pend), tmax, rip))
    lp = os.path.join(out, 'route.log')
    t0 = time.time()
    with open(lp, 'w', encoding='utf-8') as f:
        p = subprocess.Popen([sys.executable, ROUTER, '--model', dump_p,
                              '--out', os.path.join(out, 'plan_r1.json'),
                              '--report', os.path.join(out, 'rep_r1.json'),
                              '--iters', '4', '--time', str(tmax),
                              '--seed', sp, '--rip-max', rip],
                             stdout=f, stderr=subprocess.STDOUT, env=env)
        rc = p.wait()
    log('router rc=%s，用时 %ds' % (rc, time.time() - t0))
    plan = os.path.join(out, 'plan_r1.json')
    if not os.path.exists(plan):
        log('!! 没有产出计划'); return 4
    new = json.load(open(plan, encoding='utf-8'))
    nf = [e['net'] for e in new if e.get('failed')]
    segs = sum(len(e.get('lines') or []) for e in new)
    vias = sum(len(e.get('vias') or []) for e in new)
    log('新计划未布通 %d 网（旧 %d），线段 %d / 孔 %d'
        % (len(nf), len(pend), segs, vias))
    if len(nf) >= len(pend):
        log('!! 不比旧计划好，不安装（K181）')
    r = subprocess.run([sys.executable, VERIFY, '--dump', dump_p, '--plan', plan,
                        '--out', os.path.join(out, 'ver_r1.json')],
                       capture_output=True, text=True, env=env)
    log('verify rc=%s %s' % (r.returncode, (r.stdout or '')[-300:].replace('\n', ' ')))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
