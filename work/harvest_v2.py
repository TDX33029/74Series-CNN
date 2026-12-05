#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""v2 结果自动收口：把 out_v2 里「布通但还有几处间距」的计划修到 0/0 再安装。

为什么需要单独一步：`route_board.py` 跑完只保证 `errors` 很少，
但 4.000 vs 4.02 这种栅格取整误差一定会有（K63），
`repair_candidate.py` 的 tight 档能把它们清零（B06A_b4 实测 3→0）。

对 out_v2 里每个已出 route_summary 的板：
  1) 已 promote 过的（out/<板>/plan_final.json 比 out_v2 新）跳过
  2) failed>0 且 errors==0 → 只登记，不动（等下一轮重布）
  3) failed==0 且 errors>0 → 调 repair_candidate 修到 0 再 promote
  4) failed==0 且 errors==0 → 直接 promote

usage: harvest_v2.py [--dry] [--max-board-fail N]
"""
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
O1 = os.path.join(ROOT, '.work_route_20261205/out')
O2 = os.path.join(ROOT, '.work_route_20261205/out_v2')
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def jl(p):
    try:
        d = json.load(open(p, encoding='utf-8'))
        return d if isinstance(d, dict) else {}
    except Exception:
        return {}


def main():
    dry = '--dry' in sys.argv
    done = []
    for b in sorted(os.listdir(O2)):
        od = os.path.join(O2, b)
        s = jl(os.path.join(od, 'route_summary.json'))
        if not s:
            continue
        pf2 = os.path.join(od, 'plan_final.json')
        if not os.path.exists(pf2):
            continue
        fail, err = s.get('failed'), s.get('errors')
        if not isinstance(fail, int) or not isinstance(err, int):
            continue
        pf1 = os.path.join(O1, b, 'plan_final.json')
        if os.path.exists(pf1) and os.path.getmtime(pf1) > os.path.getmtime(pf2):
            continue                                   # 已经装过了
        v1 = jl(os.path.join(O1, b, 'route_summary.json')).get('failed')
        if fail == 0 and err > 0:
            log('%s 布通但有 %d 处间距 -> 定点返修' % (b, err))
            if not dry:
                r = subprocess.run([sys.executable, os.path.join(ROOT, 'work/repair_candidate.py'),
                                    b, pf2, '--dest', 'out_v2'],
                                   cwd=ROOT, env=ENV, capture_output=True, text=True,
                                   encoding='utf-8', errors='replace', timeout=7200)
                tail = [l for l in (r.stdout or '').splitlines() if l.strip()][-3:]
                log('   ' + ' | '.join(tail))
                s = jl(os.path.join(od, 'route_summary.json'))
                fail, err = s.get('failed'), s.get('errors')
        if fail == 0 and err == 0:
            log('%s 0/0 可安装（v1 失败 %s）' % (b, v1))
            if not dry:
                r = subprocess.run([sys.executable, os.path.join(ROOT, 'work/promote_v2.py'),
                                    '--boards', b], cwd=ROOT, env=ENV,
                                   capture_output=True, text=True,
                                   encoding='utf-8', errors='replace', timeout=3600)
                tail = [l for l in (r.stdout or '').splitlines() if l.strip()][-2:]
                log('   ' + ' | '.join(tail))
            done.append(b)
        elif isinstance(v1, int) and fail < v1:
            log('%s 只剩 %d 个失败（v1 %d），继续重布' % (b, fail, v1))
    log('HARVEST 可安装 %d 块: %s' % (len(done), done))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
