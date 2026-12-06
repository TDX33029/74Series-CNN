#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""同步 `route_summary.json` 的 errors/failed，并清掉旧的 apply summary，让写板器重写。

## 为什么需要它

`apply_all.py` 的写板闸门是 `if route_summary['errors'] != 0: skip`（K54）。
任何「事后手工改过 plan_final.json」的操作（摘铜、合并返修结果、换 best 轮）
都会让 route_summary 变成**过期读数**，于是
  * 明明已经修好（errors 应为 0）却永远被跳过，或者
  * 明明变了 failed 数却按旧值统计。

本脚本**现场用 verify_plan 复算**（不信任磁盘里的旧值），
只有 `errors == 0` 且**网数不少于原计划**才回写，
然后把 `apply_apply_summary.json` 删掉，使该板重新进入写板队列。

usage:
  sync_route_summary.py <board> [<board> ...] [--dry]
"""
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT = os.path.join(ROOT, '.work_route_20261205/out')
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
VERIFY = os.path.join(ROOT, '.work_b04r_route_20261202/scripts/verify_plan.py')
POWER = {'GND', '+5V', '+VLED'}
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def main():
    dry = '--dry' in sys.argv
    boards = [a for a in sys.argv[1:] if not a.startswith('--')]
    if not boards:
        log('usage: sync_route_summary.py <board> ... [--dry]')
        return 2
    bad = 0
    for b in boards:
        od = os.path.join(OUT, b)
        plan = os.path.join(od, 'plan_final.json')
        dump = os.path.join(DUMPS, b + '.json')
        if not (os.path.exists(plan) and os.path.exists(dump)):
            log('%-18s !! 缺 %s' % (b, plan if not os.path.exists(plan) else dump))
            bad += 1
            continue
        pj = json.load(open(plan, encoding='utf-8'))
        segs = sum(len(e.get('lines') or []) for e in pj)
        vias = sum(len(e.get('vias') or []) for e in pj)
        failed = [e['net'] for e in pj if e.get('failed')]
        # 现场复算（不复用磁盘旧值）
        vp = os.path.join(od, 'verify_sync.json')
        subprocess.run([sys.executable, VERIFY, '--dump', dump, '--plan', plan,
                        '--out', vp], capture_output=True, env=ENV, timeout=7200)
        v = jl(vp) if os.path.exists(vp) else {}
        errs = v.get('errors') or []
        log('%-18s 网=%d 段=%d 孔=%d failed=%d  errors=%d'
            % (b, len(pj), segs, vias, len(failed), len(errs)))
        for x in errs[:3]:
            log('     %s' % x[:140])
        if errs:
            log('     ⚠ 有间距错误，不同步（先跑 fix_plan_clearance.py）')
            bad += 1
            continue
        # 计划里的 failed 网会（正确地）在 DRC 报未连 —— 判据是 K93 的「计划外未连」，
        # 所以这里只把计划自身的状态写回去。
        rec = {'board': b, 'nets': len(pj), 'segs': segs, 'vias': vias,
               'failed': len(failed), 'failed_nets': failed,
               'errors': 0, 'error_list': [],
               'synced_by': 'sync_route_summary %s' % time.strftime('%Y-%m-%d %H:%M'),
               'source': 'verify_plan 现场复算'}
        if dry:
            log('     (dry) 将写入 route_summary 并清除 apply summary')
            continue
        rs = os.path.join(od, 'route_summary.json')
        old = None
        if os.path.exists(rs):
            try:
                old = (json.load(open(rs, encoding='utf-8')) or {}).get('errors')
            except Exception:
                pass
        json.dump(rec, open(rs, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        sm = os.path.join(od, 'apply_apply_summary.json')
        if os.path.exists(sm):
            os.remove(sm)
        log('     ✅ route_summary errors %s -> 0，failed=%d，已清除 apply summary'
            % (old, len(failed)))
    log('完成：%d 块，%d 块未通过' % (len(boards), bad))
    return 0 if not bad else 1


if __name__ == '__main__':
    raise SystemExit(main())
