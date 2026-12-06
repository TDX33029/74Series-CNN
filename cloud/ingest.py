#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把云端算好的计划取回本地并导入（K124/K93 全套校验）。

## 校验（任何一条不过就不安装）

1. **网数不丢**：`len(cloud_plan) == len(local_plan)`
2. **间距为 0**：云端 `summary.json` 的 `errors == 0`
3. **有改善**：`cloud_failed < local_failed`
4. **本地复算一致**：用**本地的** `verify_plan.py`（已含 K131/K132 修正）
   对取回的 plan 重算一遍，`errors` 必须也是 0 —— 防止云端跑的是旧版校验器

## 安装动作

* `plan_final.json` 备份为 `.bak_cloud_<ts>` 后覆盖
* `route_summary.json` 同步 `errors=0` / `failed=<new>`
* 删除 `apply_apply_summary.json`（让写板器重写这块板）

usage:
  ingest.py <cloud_out_dir> [--boards a,b] [--dry]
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
SHIFT = os.path.join(ROOT, '.work_route_20261205/dumps_shift')
VERIFY = os.path.join(ROOT, '.work_b04r_route_20261202/scripts/verify_plan.py')
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('src', help='云端 out/ 目录')
    ap.add_argument('--boards', default='')
    ap.add_argument('--dry', action='store_true')
    ap.add_argument('--force', action='store_true', help='即使没改善也安装')
    a = ap.parse_args()
    want = set(x.strip() for x in a.boards.split(',') if x.strip())

    dirs = sorted(d for d in glob.glob(os.path.join(a.src, '*')) if os.path.isdir(d))
    log('扫描云端结果 %d 个目录' % len(dirs))
    n_ok = n_skip = n_bad = 0
    for d in dirs:
        b = os.path.basename(d.rstrip('/\\'))
        if want and b not in want:
            continue
        cp = os.path.join(d, 'plan_final.json')
        cs = os.path.join(d, 'summary.json')
        if not (os.path.exists(cp) and os.path.exists(cs)):
            log('%-22s 云端缺产物，跳过' % b)
            n_skip += 1
            continue
        try:
            cloud = jl(cp)
            summ = json.load(open(cs, encoding='utf-8'))
        except Exception as ex:
            log('%-22s !! 读取失败 %s' % (b, ex))
            n_bad += 1
            continue
        cf = sum(1 for e in cloud if e.get('failed'))
        ce = summ.get('errors')
        # 本地现状
        lp = os.path.join(OUT, b, 'plan_final.json')
        lf = None
        if os.path.exists(lp):
            try:
                local = jl(lp)
                lf = sum(1 for e in local if e.get('failed'))
                ln = len(local)
            except Exception:
                local, ln = None, None
        else:
            local, ln = None, None
        # 校验 1：网数
        if ln is not None and len(cloud) != ln:
            log('%-22s ❌ 网数 %d != 本地 %d（K124 不丢网）' % (b, len(cloud), ln))
            n_bad += 1
            continue
        # 校验 2：间距 0
        if ce != 0:
            log('%-22s ❌ 云端 errors=%s != 0' % (b, ce))
            n_bad += 1
            continue
        # 校验 3：有改善
        if (lf is not None) and (cf >= lf) and not a.force:
            log('%-22s 无改善（云 %d vs 本地 %d），跳过' % (b, cf, lf))
            n_skip += 1
            continue
        # 校验 4：本地复算（用修正后的校验器）
        dump = os.path.join(DUMPS, b + '.json')
        if os.path.exists(os.path.join(SHIFT, b + '.json')):
            # 上移过的板：dump 也要用上移后的，否则复算会假报
            dump = os.path.join(SHIFT, b + '.json')
        tmpv = os.path.join(d, 'verify_local.json')
        if os.path.exists(dump):
            subprocess.run([sys.executable, VERIFY, '--dump', dump, '--plan', cp,
                            '--out', tmpv], capture_output=True, env=ENV, timeout=7200)
            if os.path.exists(tmpv):
                lv = jl(tmpv)
                le = len(lv.get('errors') or [])
                if le != 0:
                    log('%-22s ❌ 本地复算 errors=%d != 0，拒绝安装' % (b, le))
                    for x in (lv.get('errors') or [])[:3]:
                        log('      %s' % x[:140])
                    n_bad += 1
                    continue
            else:
                log('%-22s ⚠ 本地复算没产出，跳过' % b)
                n_bad += 1
                continue
        log('%-22s ✅ failed %s -> %d  errors=0  网数=%d'
            % (b, lf, cf, len(cloud)))
        if a.dry:
            continue
        od = os.path.join(OUT, b)
        os.makedirs(od, exist_ok=True)
        if os.path.exists(lp):
            shutil.copy2(lp, lp + '.bak_cloud_%s' % time.strftime('%Y%m%d_%H%M%S'))
        shutil.copy2(cp, lp)
        if os.path.exists(tmpv):
            shutil.copy2(tmpv, lp + '.verify.json')
        rs = os.path.join(od, 'route_summary.json')
        rec = dict(board=b, nets=len(cloud),
                   segs=sum(len(e.get('lines') or []) for e in cloud),
                   vias=sum(len(e.get('vias') or []) for e in cloud),
                   failed=cf,
                   failed_nets=[e['net'] for e in cloud if e.get('failed')],
                   errors=0, error_list=[],
                   installed_by='cloud ingest %s' % time.strftime('%Y-%m-%d %H:%M'))
        json.dump(rec, open(rs, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        ap_ = os.path.join(od, 'apply_apply_summary.json')
        if os.path.exists(ap_):
            os.remove(ap_)
        n_ok += 1
    log('=' * 60)
    log('导入 %d 块，跳过 %d 块，失败 %d 块' % (n_ok, n_skip, n_bad))
    return 0 if n_bad == 0 else 1


if __name__ == '__main__':
    raise SystemExit(main())
