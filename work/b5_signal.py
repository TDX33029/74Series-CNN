#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B09A_FC2_b5 信号补布：拿现场铜当障碍，只重布计划里 failed 的 12 个网。

步骤：
  1. 用 `power_finish.snapshot()` 取现场 dump（list --include-pads + track-list + via-list）
  2. 旧 plan_final.json 当 seed，把这 12 个网置空并标 failed
  3. route_board.py 跑 7200s / 3 轮 / rip_max 16（K94/K97）
产物：.work_route_20261205/out_b5fix/plan_final.json
"""
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import groups as G                       # noqa: E402
import power_finish as P                 # noqa: E402

BOARD = 'B09A_FC2_b5'
OUT = os.path.join(ROOT, '.work_route_20261205/out_b5fix')
OLD = os.path.join(ROOT, '.work_route_20261205/out', BOARD, 'plan_final.json')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def main():
    g, no = BOARD.rsplit('_b', 1)
    proj = G.proj_of(g)
    pcb = G.docs(g)[int(no)]['pcb']
    win = P.window()
    if not win:
        log('!! 无窗口')
        return 2
    base = ['--doc', pcb, '--project', proj, '--window', win]
    with G.lock('b5-sig', timeout=28800):
        P.call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                '--skip-version-check', '--window', win], 900)
        time.sleep(2)
        n = P.ready(base, pcb, proj, win)
        if not n:
            log('!! 文档未就绪')
            return 3
        log('%s 就绪（%d 器件），取现场 dump' % (BOARD, n))
        raw = P.snapshot(base)
        d = os.path.join(ROOT, '.work_route_20261205/dumps_v3')
        os.makedirs(d, exist_ok=True)
        dp = os.path.join(d, BOARD + '.json')
        json.dump(raw, open(dp, 'w', encoding='utf-8'), ensure_ascii=False)
        log('dump -> %s（线 %d / 孔 %d / 器件 %d）'
            % (dp, len(raw['copper']['lines']), len(raw['copper']['vias']),
               len(raw['components'])))
    old = json.load(open(OLD, encoding='utf-8'))
    pend = {e['net'] for e in old if e.get('failed')}
    log('旧计划 failed %d 个网' % len(pend))
    seed = [dict(e, lines=[], vias=[], failed=True) if e['net'] in pend else e for e in old]
    os.makedirs(OUT, exist_ok=True)
    sp = os.path.join(OUT, 'seed.json')
    json.dump(seed, open(sp, 'w', encoding='utf-8'), ensure_ascii=False)
    env = dict(os.environ, MSYS_NO_PATHCONV='1', ROUTE_W='2.0', ROUTE_ORDER='short',
               ROUTE_VIA_PAD_INFLATE='18', ROUTE_STEP='10',
               ROUTE_MAX_EXPAND=os.environ.get('ROUTE_MAX_EXPAND', '8000000'))
    ROUTER = '.work_b04r_route_20261202/scripts/router_neg18.py'
    log('启动 router_neg18（待布 %d 网，7200s，seed=旧计划）' % len(pend))
    lp = os.path.join(OUT, 'route.log')
    with open(lp, 'w', encoding='utf-8') as f:
        p = subprocess.Popen([sys.executable, ROUTER, '--model', dp,
                              '--out', os.path.join(OUT, 'plan_r1.json'),
                              '--report', os.path.join(OUT, 'rep_r1.json'),
                              '--iters', '4', '--time', '7200',
                              '--seed', sp, '--rip-max', '16'],
                             stdout=f, stderr=subprocess.STDOUT, env=env)
        rc = p.wait()
    log('router rc=%s' % rc)
    plan = os.path.join(OUT, 'plan_r1.json')
    if not os.path.exists(plan):
        log('!! 没有产出计划（看 route.log 末尾）')
        return 4
    rc2 = subprocess.run([sys.executable,
                          '.work_b04r_route_20261202/scripts/verify_plan.py',
                          '--dump', dp, '--plan', plan,
                          '--out', os.path.join(OUT, 'ver_r1.json')],
                         capture_output=True, text=True, env=env)
    log('verify rc=%s %s' % (rc2.returncode, (rc2.stdout or '')[-300:].replace('\n', ' ')))
    for f2 in ('route_summary.json',):
        fp = os.path.join(OUT, f2)
        if os.path.exists(fp):
            s = json.load(open(fp, encoding='utf-8'))
            log('failed=%s segs=%s vias=%s errors=%s'
                % (len(s.get('failed_nets') or []), s.get('segs'), s.get('vias'),
                   s.get('errors')))
            log('  %s' % (s.get('failed_nets') or [])[:6])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
