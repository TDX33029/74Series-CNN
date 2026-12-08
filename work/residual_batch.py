#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""残网（1~5 个）批量补布：dump → 只重布这些网 → verify。

用户口径（2026-12-08）：残网 ≤5 的板由 AI 补完残网再做电源铺铜；>5 的跳过。

子命令：
  python work/residual_batch.py list                 # 列出待补的板与网
  python work/residual_batch.py dump  [--limit N]    # 串行取现场快照（碰 EDA）
  python work/residual_batch.py route <board> [--time 7200]   # 离线重布单板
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
import power_finish as P            # noqa: E402
from edalock import eda_lock        # noqa: E402

ROUTER = '.work_b04r_route_20261202/scripts/router_neg18.py'
VERIFY = '.work_b04r_route_20261202/scripts/verify_plan.py'
DUMPS = '.work_route_20261205/dumps_fix'
OUTD = '.work_route_20261205/out_fix2'
MAXN = 5


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


BOARD_DOCS = json.load(open('.work_route_20261205/board_docs.json', encoding='utf-8'))


def residuals():
    """{board: [nets]}，只收 1..MAXN 个残网的板。"""
    acc = {}
    for f in ('.work_route_20261205/drc_sweep.json',
              '.work_route_20261205/status_live.json'):
        d = json.load(open(f, encoding='utf-8'))
        for b, v in (d or {}).items():
            if not isinstance(v, dict):
                continue
            nets = v.get('unconnected_sig') or []
            if nets:
                acc.setdefault(b, []).extend(nets)
    out = {}
    for b, nets in acc.items():
        u = sorted(set(nets))
        if 1 <= len(u) <= MAXN and b in BOARD_DOCS:
            out[b] = u
    return out


def plan_of(b):
    """旧计划（用作 seed）：B05~B10 在 out/<b>/plan_final.json。"""
    for p in (os.path.join('.work_route_20261205/out', b, 'plan_final.json'),
              os.path.join('.work_route_20261205/out_fix', b, 'plan_final.json')):
        if os.path.exists(p):
            return p
    return ''


def do_dump(limit=None):
    todo = residuals()
    names = sorted(todo)
    if limit:
        names = names[:int(limit)]
    os.makedirs(DUMPS, exist_ok=True)
    w = P.window()
    if not w:
        log('!! 无窗口'); return 2
    with eda_lock(timeout=28800, tag='res-dump'):
        for b in names:
            dp = os.path.join(DUMPS, b + '.json')
            if os.path.exists(dp):
                log('  %-18s 已有 dump，跳过' % b); continue
            proj, pcb = P.resolve(b)
            base = ['--doc', pcb, '--project', proj, '--window', w]
            P.call(['project', 'open', '--project-uuid', proj,
                    '--allow-discard-unsaved', '--skip-version-check',
                    '--window', w], 900)
            n = P.ready(base, pcb, proj, w)
            if not n:
                log('  %-18s !! 文档未就绪' % b); continue
            raw = P.snapshot(base)
            json.dump(raw, open(dp, 'w', encoding='utf-8'), ensure_ascii=False)
            log('  %-18s 器件 %d 线 %d 孔 %d'
                % (b, len(raw['components']), len(raw['copper']['lines']),
                   len(raw['copper']['vias'])))
    return 0


def do_route(b, tmax=7200, rip='16'):
    nets = residuals().get(b)
    if not nets:
        log('%s 没有残网' % b); return 0
    dump = os.path.join(DUMPS, b + '.json')
    if not os.path.exists(dump):
        log('!! 缺 dump：先跑 dump'); return 3
    out = os.path.join(OUTD, b)
    os.makedirs(out, exist_ok=True)
    old_p = plan_of(b)
    seed = json.load(open(old_p, encoding='utf-8')) if old_p else []
    json.dump(seed, open(os.path.join(out, 'seed.json'), 'w', encoding='utf-8'),
              ensure_ascii=False)
    only = os.path.join(out, 'only.json')
    json.dump(nets, open(only, 'w', encoding='utf-8'), ensure_ascii=False)
    log('%s 残网 %d：%s（seed=%s）' % (b, len(nets), ','.join(nets[:4]), old_p or '空'))
    env = dict(os.environ, MSYS_NO_PATHCONV='1', ROUTE_W='2.0', ROUTE_ORDER='short',
               ROUTE_VIA_PAD_INFLATE='18', ROUTE_STEP='10',
               ROUTE_MAX_EXPAND='8000000')
    lp = os.path.join(out, 'route.log')
    t0 = time.time()
    with open(lp, 'w', encoding='utf-8') as f:
        p = subprocess.Popen([sys.executable, ROUTER, '--model', dump,
                              '--out', os.path.join(out, 'plan_r1.json'),
                              '--report', os.path.join(out, 'rep_r1.json'),
                              '--iters', '4', '--time', str(tmax),
                              '--seed', os.path.join(out, 'seed.json'),
                              '--only', only, '--rip-max', rip],
                             stdout=f, stderr=subprocess.STDOUT, env=env)
        rc = p.wait()
    log('%s router rc=%s %ds' % (b, rc, time.time() - t0))
    plan = os.path.join(out, 'plan_r1.json')
    if not os.path.exists(plan):
        log('!! 无计划产出'); return 4
    new = json.load(open(plan, encoding='utf-8'))
    got = {e['net'] for e in new if not e.get('failed') and (e.get('lines') or e.get('vias'))}
    ok = [n for n in nets if n in got]
    log('%s 补通 %d/%d %s' % (b, len(ok), len(nets),
                             '' if len(ok) == len(nets) else '（剩余 %s）'
                             % ','.join(n for n in nets if n not in got)[:120]))
    r = subprocess.run([sys.executable, VERIFY, '--dump', dump, '--plan', plan,
                        '--out', os.path.join(out, 'ver_r1.json')],
                       capture_output=True, text=True, env=env)
    log('%s verify rc=%s %s' % (b, r.returncode, (r.stdout or '')[-240:].replace('\n', ' ')))
    return 0


def main():
    a = sys.argv[1:]
    if not a or a[0] == 'list':
        r = residuals()
        log('待补残网 %d 块 / %d 网' % (len(r), sum(len(v) for v in r.values())))
        for b in sorted(r):
            print('  %-18s %s' % (b, ', '.join(r[b])))
        return 0
    if a[0] == 'dump':
        return do_dump(a[a.index('--limit') + 1] if '--limit' in a else None)
    if a[0] == 'route':
        tmax = int(a[a.index('--time') + 1]) if '--time' in a else 7200
        return do_route(a[1], tmax)
    print(__doc__); return 1


if __name__ == '__main__':
    raise SystemExit(main())
