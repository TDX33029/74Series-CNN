#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把云端布线结果取回本地、离线复核、转成可写板的结构。

云端 `run_cloud.py` 产出 `job/out/<board>/plan_final.json`（与上传的 dump 同坐标系，
即 res_all 的归一化空间）；这里：
  1. scp 下载 plan_final.json + summary.json
  2. 用本地 verify_plan 对 `dumps_now/<board>.json` 复算（基线 vs 新计划，新增间距必须 0）
  3. 与种子（现场铜）逐网比几何 → changed.json
  4. 写 out_all/<board>/{plan_r1.json,changed.json,clearance_gate.json}
之后 `python work/pipe.py apply-loop` 会自动把它写进 EDA（含铺铜重建 + 原生 DRC）。

usage: cloud_ingest.py [--boards a,b] [--dry]
"""
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
import res_all as R                       # noqa: E402

HOST = 'xc7a75t@cancon.hpccube.com'
PORT = '65023'
KEY = os.path.expanduser('~/.ssh/cancon_rsa')
REMOTE = '/public/home/xc7a75t/pcbroute/job/out'
DL = '.work_route_20261205/cloud_dl'


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def scp(remote, local):
    os.makedirs(os.path.dirname(local), exist_ok=True)
    r = subprocess.run(['scp', '-i', KEY, '-P', PORT,
                        '-o', 'StrictHostKeyChecking=no',
                        '%s:%s' % (HOST, remote), local],
                       capture_output=True, text=True)
    return r.returncode == 0


def main():
    a = sys.argv[1:]
    boards = a[a.index('--boards') + 1].split(',') if '--boards' in a \
        else json.load(open('.work_route_20261205/cloud_boards.json', encoding='utf-8'))
    dry = '--dry' in a
    ok = []
    for b in boards:
        src = '%s/%s/plan_final.json' % (REMOTE, b)
        dst = os.path.join(DL, b, 'plan_final.json')
        if not (os.path.exists(dst) and os.path.getsize(dst) > 100):
            if not scp(src, dst):
                log('%-18s 云端还没有 plan_final' % b)
                continue
        try:
            plan = json.load(open(dst, encoding='utf-8'))
        except Exception:
            log('%-18s plan 解析失败' % b)
            continue
        out = os.path.join(R.OUTD, b)
        os.makedirs(out, exist_ok=True)
        if os.path.exists(os.path.join(out, 'applied.json')):
            log('%-18s 已写板，跳过' % b)
            continue
        if os.path.exists(os.path.join(out, 'plan_r1.json')) and '--force' not in a:
            log('%-18s 本地已有计划，跳过（--force 覆盖）' % b)
            continue
        dump_p = os.path.join(R.DUMPS, b + '.json')
        # 种子必须存在（apply 的 diff 基准）
        seed_p = os.path.join(out, 'seed.json')
        if not os.path.exists(seed_p):
            log('%-18s 缺本地 seed，跳过（先 res_all route 生成）' % b)
            continue
        json.dump(plan, open(os.path.join(out, 'plan_r1.json'), 'w',
                             encoding='utf-8'), ensure_ascii=False)
        bcl, _, _ = R._verify(dump_p, seed_p, os.path.join(out, 'ver_seed.json'))
        ncl, _, v = R._verify(dump_p, os.path.join(out, 'plan_r1.json'),
                              os.path.join(out, 'ver_r1.json'))
        new = [e for e in (ncl or []) if e not in (bcl or [])]
        json.dump({'baseline': len(bcl or []), 'planned': len(ncl or []), 'new': new},
                  open(os.path.join(out, 'clearance_gate.json'), 'w',
                       encoding='utf-8'), ensure_ascii=False, indent=1)
        R.do_diff(b, quiet=True)
        got = sum(1 for e in plan if not e.get('failed') and (e.get('lines') or e.get('vias')))
        res = sum(1 for e in plan if e.get('failed'))
        log('%-18s 布通 %d 失败 %d | 基线间距 %d 新计划 %d 新增 %d'
            % (b, got, res, len(bcl or []), len(ncl or []), len(new)))
        if not new:
            ok.append(b)
    log('可写板 %d/%d：%s' % (len(ok), len(boards), ','.join(ok)[:200]))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
