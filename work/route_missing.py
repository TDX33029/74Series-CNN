#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把「跑完中途死掉、没出 plan_final」的板重新布一遍（输出到 out_v2）。

这 4 块（B06A_b3、B09A_b3/b4/b5）在 out/ 里只有 plan_n1 / plan_r1，
说明 route_board.py 在 repair 轮就退出了（预算到/被看门狗杀），从没写终态。
route_v2.py 只收「out/ 里已有 plan_final」的板，所以另起这个。

模型：ROUTE_W=2.0 / ROUTE_ORDER=short / ROUTE_VIA_PAD_INFLATE=18（K83 合法下限 17.99）。
注意：13 从来没被读过（router_v18 里是硬编码 30），现在才真正可调且被钳到合法下限。

usage: route_missing.py B06A_CONV2_b3 [B09A_FC2_b3 ...] [--time 7200]
"""
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
OUT2 = os.path.join(ROOT, '.work_route_20261205/out_v2')
LOGS = os.path.join(ROOT, '.work_route_20261205/logs_v2')
ROUTER = os.path.join(ROOT, '.work_b05r_route_20261202/route_board.py')
ENV = dict(os.environ, MSYS_NO_PATHCONV='1', ROUTE_W='2.0', ROUTE_ORDER='short',
           ROUTE_VIA_PAD_INFLATE='18')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def main():
    args = sys.argv[1:]
    a = [x for x in args if not x.startswith('--')]
    tsec = 7200
    outroot = OUT2
    for i, x in enumerate(sys.argv):
        if x == '--time' and i + 1 < len(sys.argv):
            tsec = int(sys.argv[i + 1])
        if x == '--out' and i + 1 < len(sys.argv):
            outroot = sys.argv[i + 1]
    # 本次只保留「不是参数值」的板名
    a = [x for x in a if x not in ('--time', str(tsec), '--out', outroot)]
    os.makedirs(LOGS, exist_ok=True)
    for b in a:
        dump = os.path.join(DUMPS, b + '.json')
        od = os.path.join(outroot.rstrip('/\\'), b)
        if not os.path.exists(dump):
            log('%s 无 dump，跳过' % b)
            continue
        os.makedirs(od, exist_ok=True)
        lp = os.path.join(LOGS, b + '.log')
        log('启动 %s (--time %d) -> %s' % (b, tsec, lp))
        t0 = time.time()
        with open(lp, 'w', encoding='utf-8') as f:
            p = subprocess.Popen([sys.executable, ROUTER, dump, od, '--step', '10',
                                  '--time', str(tsec), '--rounds', '3'],
                                 stdout=f, stderr=subprocess.STDOUT, env=ENV)
            rc = p.wait()
        log('%s 结束 rc=%s %.0fs' % (b, rc, time.time() - t0))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
