#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 out_v2 的布线计划提升为定稿（只做「确实更好」的板）。

判据（三条全满足才安装）：
  1) v2 的 route_summary.errors == 0（间距错误 0；90° 拐角按 F3 不算）
  2) v2 的 failed 严格少于 v1
  3) v2 的 plan_final.json 经 verify_plan 复算后 errors 仍为 0（不复用布线器的自检）

安装动作：备份 out/<板>/plan_final.json → 覆盖 → 删掉该板的 apply_apply_summary.json，
让 `apply_all.py --skip-done` 知道这块板要重写。

usage: promote_v2.py [--boards a,b] [--dry]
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
OUT1 = os.path.join(ROOT, '.work_route_20261205/out')
OUT2 = os.path.join(ROOT, '.work_route_20261205/out_v2')
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
VERIFY = os.path.join(ROOT, '.work_b04r_route_20261202/scripts/verify_plan.py')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def summ(p):
    return json.load(open(p, encoding='utf-8')) if os.path.exists(p) else {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--boards', default='')
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    only = {x for x in a.boards.split(',') if x}
    rows = []
    for p in sorted(glob.glob(os.path.join(OUT2, '*', 'route_summary.json'))):
        b = os.path.basename(os.path.dirname(p))
        if only and b not in only:
            continue
        v2 = summ(p)
        v1 = summ(os.path.join(OUT1, b, 'route_summary.json'))
        f1, f2 = v1.get('failed'), v2.get('failed')
        e2 = v2.get('errors')
        pf2 = os.path.join(OUT2, b, 'plan_final.json')
        if f1 is None or f2 is None or not os.path.exists(pf2):
            log('%-18s 跳过（缺 v1/v2 计划）' % b)
            continue
        if e2 != 0:
            log('%-18s 跳过（v2 间距错误 %s，先返修）' % (b, e2))
            continue
        if f2 >= f1:
            log('%-18s 不安装（v1 失败 %d → v2 %d，没有改善）' % (b, f1, f2))
            continue
        # 独立复算（E5：不采信布线器自检）
        vp = os.path.join(OUT2, b, 'verify_promote.json')
        r = subprocess.run([sys.executable, VERIFY, '--dump', os.path.join(DUMPS, b + '.json'),
                            '--plan', pf2, '--out', vp], capture_output=True, text=True,
                           encoding='utf-8', errors='replace',
                           env=dict(os.environ, MSYS_NO_PATHCONV='1'), timeout=3600)
        d = summ(vp)
        errs = len(d.get('errors') or [])
        nfail = len(d.get('failed') or [])
        if errs:
            log('%-18s 跳过（复算 errors=%d，示例 %s）'
                % (b, errs, (d.get('errors') or [''])[0]))
            continue
        rows.append((b, f1, f2, nfail))
        log('%-18s 可安装：失败 %d → %d（复算 failed=%d，errors=0）' % (b, f1, f2, nfail))
    if a.dry:
        log('dry：可安装 %d 块' % len(rows))
        return 0
    for b, f1, f2, nfail in rows:
        src = os.path.join(OUT2, b, 'plan_final.json')
        dst = os.path.join(OUT1, b, 'plan_final.json')
        bak = dst + '.bak_v1_%s' % time.strftime('%H%M%S')
        shutil.copy2(dst, bak)
        shutil.copy2(src, dst)
        s = summ(os.path.join(OUT1, b, 'route_summary.json'))
        s.update(failed=nfail, errors=0,
                 nets=s.get('nets') if s.get('nets') else None,
                 promoted_from='v2', promoted_at=time.strftime('%Y-%m-%d %H:%M:%S'))
        # 用复算结果把 failed_nets / segs / vias 一起更新，避免 summary 与计划脱节
        d = summ(os.path.join(OUT2, b, 'verify_promote.json'))
        s['failed_nets'] = d.get('failed') or []
        s['segs'] = sum(len(e['lines']) for e in json.load(open(dst, encoding='utf-8')))
        s['vias'] = sum(len(e.get('vias') or []) for e in json.load(open(dst, encoding='utf-8')))
        json.dump(s, open(os.path.join(OUT1, b, 'route_summary.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        sp = os.path.join(OUT1, b, 'apply_apply_summary.json')
        if os.path.exists(sp):
            os.remove(sp)                 # 让 apply_all --skip-done 重写这块板
        log('已安装 %s（失败 %d → %d，备份 %s）' % (b, f1, f2, os.path.basename(bak)))
    log('PROMOTED %d 块' % len(rows))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
