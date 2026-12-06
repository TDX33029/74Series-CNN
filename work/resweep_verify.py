#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""全批离线复算（用**修正后**的 verify_plan，K131/K132）。

用途：K131（TH 层集合）修好后，之前所有「离线 errors=0」的结论都要重算一遍。
本脚本并发跑 verify_plan（纯离线，不碰 EDA，可并发 ≤6），
把结果汇总成一张表，方便看哪些板其实有隐藏间距错误。

usage:
  resweep_verify.py [--only B06A] [--jobs 5]
"""
import argparse
import glob
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT = os.path.join(ROOT, '.work_route_20261205/out')
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
VERIFY = os.path.join(ROOT, '.work_b04r_route_20261202/scripts/verify_plan.py')
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def one(b):
    dump = os.path.join(DUMPS, b + '.json')
    plan = os.path.join(OUT, b, 'plan_final.json')
    if not (os.path.exists(dump) and os.path.exists(plan)):
        return None
    vp = os.path.join(OUT, b, 'v_resweep.json')
    t0 = time.time()
    try:
        subprocess.run([sys.executable, VERIFY, '--dump', dump, '--plan', plan,
                        '--out', vp], capture_output=True, env=ENV, timeout=3600)
    except subprocess.TimeoutExpired:
        return {'board': b, 'error': 'timeout'}
    if not os.path.exists(vp):
        return {'board': b, 'error': 'no output'}
    v = jl(vp)
    errs = v.get('errors') or []
    pj = json.load(open(plan, encoding='utf-8'))
    return {'board': b, 'nets': len(pj),
            'segs': sum(len(e.get('lines') or []) for e in pj),
            'failed': sum(1 for e in pj if e.get('failed')),
            'errors': len(errs), 'err_list': errs[:6],
            'secs': round(time.time() - t0, 1)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='')
    ap.add_argument('--jobs', type=int, default=5)
    a = ap.parse_args()
    boards = sorted(os.path.basename(d.rstrip('/\\')) for d in glob.glob(os.path.join(OUT, '*/')))
    if a.only:
        boards = [b for b in boards if b.startswith(a.only)]
    log('复算 %d 块（jobs=%d，K131/K132 修正后的校验器）' % (len(boards), a.jobs))
    res = []
    with ThreadPoolExecutor(max_workers=a.jobs) as ex:
        for r in ex.map(one, boards):
            if r:
                res.append(r)
                if r.get('error'):
                    log('  %-20s !! %s' % (r['board'], r['error']))
                else:
                    log('  %-20s 网%3d 段%4d failed%2d errors%2d (%.0fs)'
                        % (r['board'], r['nets'], r['segs'], r['failed'],
                           r['errors'], r['secs']))
    bad = [r for r in res if r.get('errors')]
    log('=' * 60)
    log('复算完成：%d 块，errors=0 的 %d 块，有间距错误 %d 块'
        % (len(res), len(res) - len(bad), len(bad)))
    if bad:
        log('⚠ 有隐藏间距（K131/K132 之前查不出）的板：')
        for r in bad:
            log('  %-20s errors=%d' % (r['board'], r['errors']))
            for x in r.get('err_list') or []:
                log('       %s' % x[:150])
    rp = os.path.join(ROOT, '.work_route_20261205/resweep.json')
    json.dump(res, open(rp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log('明细: %s' % rp)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
