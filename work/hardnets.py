#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""难网定点返修（任务 3 的第一手段：不动布局，先给足算力重试）。

对每块 plan_final 里 failed 的网，用 seed=现有计划 + --only 只重布这些网：
  * ROUTE_MAX_EXPAND 放到 20M（长边一次给足，K60）
  * 收紧 inflation（14.5 / 12 / 23，K63），因为已有铜必须保持真实间距
  * --rip-max 12（允许拆开挡路的邻网）
验证 errors 必须 0；failed 数下降才安装（先备份 plan_final.json）。

usage: hardnets.py [--groups B06A] [--only B06A_CONV2_b1] [--time 2400] [--dry]
"""
import argparse
import glob
import json
import os
import shutil
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT = os.path.join(ROOT, '.work_route_20261205/out')
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
LOGS = os.path.join(ROOT, '.work_route_20261205/hard')
ROUTER = os.path.join(ROOT, '.work_b04r_route_20261202/scripts/router_neg18.py')
NORM = os.path.join(ROOT, '.work_b04r_all_20261202/normalize_plan.py')
VERIFY = os.path.join(ROOT, '.work_b04r_route_20261202/scripts/verify_plan.py')
ENV = dict(os.environ, MSYS_NO_PATHCONV='1', ROUTE_W='2.0',
           ROUTE_MAX_EXPAND='20000000',
           ROUTE_PAD_INFLATE='12', ROUTE_TRACK_INFLATE='14.5',
           ROUTE_VIA_TRK_INFLATE='23', ROUTE_ORDER='short')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def verify(dump, plan, outp):
    r = subprocess.run([sys.executable, VERIFY, '--dump', dump, '--plan', plan,
                        '--out', outp], capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=ENV, timeout=3600)
    try:
        d = json.load(open(outp, encoding='utf-8'))
    except Exception:
        return 999, [], r.stdout[-200:]
    return len(d.get('errors') or []), (d.get('failed') or []), ''


def one(b, tsec, dry):
    od = os.path.join(OUT, b)
    dump = os.path.join(DUMPS, b + '.json')
    pf = os.path.join(od, 'plan_final.json')
    s = json.load(open(os.path.join(od, 'route_summary.json'), encoding='utf-8'))
    pend = s.get('failed_nets') or []
    if not pend:
        log('%s 无难网' % b)
        return True
    nets = sum(1 for e in json.load(open(pf, encoding='utf-8')) if not e.get('failed'))
    tot = len(json.load(open(pf, encoding='utf-8')))
    log('%s 难网 %d/%d: %s' % (b, len(pend), tot, pend[:4]))
    if dry:
        return False
    os.makedirs(LOGS, exist_ok=True)
    only = os.path.join(od, 'only_hard.json')
    json.dump(sorted(pend), open(only, 'w', encoding='utf-8'))
    cand = os.path.join(od, 'plan_hard.json')
    rep = os.path.join(od, 'rep_hard.json')
    t0 = time.time()
    r = subprocess.run([sys.executable, ROUTER, '--model', dump, '--out', cand,
                        '--report', rep, '--iters', '3', '--time', str(tsec),
                        '--seed', pf, '--only', only, '--rip-max', '12'],
                       capture_output=True, text=True, encoding='utf-8',
                       errors='replace', env=dict(ENV, ROUTE_STEP='10'), timeout=tsec + 1800)
    log('   router rc=%d %.0fs %s' % (r.returncode, time.time() - t0,
                                      (r.stdout or '').strip().splitlines()[-1:]))
    if not os.path.exists(cand):
        return False
    nrm = os.path.join(od, 'plan_hard_norm.json')
    subprocess.run([sys.executable, NORM, cand, nrm], env=ENV, timeout=900)
    n, failed, msg = verify(dump, nrm, os.path.join(od, 'ver_hard.json'))
    still = len(failed)
    log('   验证 errors=%d failed=%d' % (n, still))
    if n != 0:
        log('   !! 有间距错误，不安装')
        return False
    if still >= len(pend):
        log('   没有改善，保持原计划')
        return False
    bak = pf + '.bak_hard_%s' % time.strftime('%H%M%S')
    shutil.copy2(pf, bak)
    shutil.copy2(nrm, pf)
    v = json.load(open(os.path.join(od, 'ver_hard.json'), encoding='utf-8'))
    s.update(errors=0, failed=still, failed_nets=v.get('failed') or [],
             nets=v.get('routed_nets'),
             segs=sum(len(e['lines']) for e in json.load(open(pf, encoding='utf-8'))),
             vias=sum(len(e.get('vias') or []) for e in json.load(open(pf, encoding='utf-8'))),
             hard_fix_at=time.strftime('%Y-%m-%d %H:%M:%S'))
    json.dump(s, open(os.path.join(od, 'route_summary.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    log('   已安装：failed %d -> %d（备份 %s）' % (len(pend), still, os.path.basename(bak)))
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--groups', default='')
    ap.add_argument('--only', default='')
    ap.add_argument('--time', type=int, default=2400)
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    groups = [x for x in a.groups.split(',') if x]
    only = {x for x in a.only.split(',') if x}
    rows = []
    for p in sorted(glob.glob(os.path.join(OUT, '*', 'route_summary.json'))):
        b = os.path.basename(os.path.dirname(p))
        if groups and not any(b.startswith(g) for g in groups):
            continue
        if only and b not in only:
            continue
        rows.append(b)
    log('难网返修 %d 块' % len(rows))
    done = 0
    for b in rows:
        if one(b, a.time, a.dry):
            done += 1
    log('HARDNETDONE 改善 %d/%d' % (done, len(rows)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
