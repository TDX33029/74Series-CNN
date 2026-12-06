#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""挑出「应该上云计算」的板，并把它们的 dump 复制到 cloud/job/dumps/。

## 挑板规则

**必须算的**：
  1. `plan_final.json` 里 `failed > 0`（有难网）
  2. 或者完全没有 `plan_final.json`（还没排过）

**不算的**：
  * `failed == 0` 且 `errors == 0`（已完工，K93 已验）

## 上移过的板

如果 `dumps_shift/<board>.json` 存在（IC 已上移），**优先用它** ——
这样云上算出来的计划就是按新布局的。

usage:
  pack_dumps.py [--only-hard] [--all] [--out cloud/job/dumps]
"""
import argparse
import glob
import json
import os
import shutil

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT = os.path.join(ROOT, '.work_route_20261205/out')
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
SHIFT = os.path.join(ROOT, '.work_route_20261205/dumps_shift')
DEST = os.path.join(ROOT, 'cloud/job/dumps')


def log(s):
    print(s, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only-hard', action='store_true', help='只要有 failed 或没计划的')
    ap.add_argument('--all', action='store_true', help='全部传（含已完工的）')
    ap.add_argument('--out', default=DEST)
    a = ap.parse_args()
    os.makedirs(a.out, exist_ok=True)

    picked = []
    skipped = []
    for p in sorted(glob.glob(os.path.join(DUMPS, '*.json'))):
        bn = os.path.basename(p)
        if '.bak' in bn or '.capture' in bn:
            continue
        b = bn[:-5]
        pf = os.path.join(OUT, b, 'plan_final.json')
        f = None
        if os.path.exists(pf):
            try:
                pj = json.load(open(pf, encoding='utf-8'))
                f = sum(1 for e in pj if e.get('failed'))
            except Exception:
                f = None
        need = (f is None) or (f > 0)
        if a.all or (not a.only_hard) or need:
            # 优先用上移后的 dump
            sp = os.path.join(SHIFT, b + '.json')
            src = sp if os.path.exists(sp) else p
            dst = os.path.join(a.out, b + '.json')
            shutil.copy2(src, dst)
            picked.append((b, f, 'shift' if src == sp else 'orig',
                           os.path.getsize(dst)))
        else:
            skipped.append((b, f))

    log('打包 %d 块 -> %s' % (len(picked), a.out))
    log('%-22s %8s %7s %10s' % ('板', 'failed', '来源', '大小'))
    for b, f, tag, sz in picked:
        log('%-22s %8s %7s %9.1f MB' % (b, f, tag, sz / 1024 / 1024))
    tot = sum(x[3] for x in picked)
    log('-' * 52)
    log('合计 %.1f MB，跳过 %d 块（已完工）' % (tot / 1024 / 1024, len(skipped)))


if __name__ == '__main__':
    main()
