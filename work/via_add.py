#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""plan-apply 报 `via-missing` 时补打过孔（实测 B12-1：计划 6 孔，viasCreated=0）。

`plan-apply` 在部分板上会创建走线但**一个孔都不建**（`viasCreated: 0`、
mismatch 全是 `via-missing`），此时用 `pcb via` 逐孔补打，再 save/reload 复核。

usage: via_add.py <board> <plan.json> [--nets a,b] [--dry]
plan.json 必须是**EDA 坐标**（res_all apply 生成的 plan_apply.json）。
"""
import json
import os
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import power_finish as P                       # noqa: E402
from edalock import eda_lock                   # noqa: E402


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def vias_of(base):
    rc, so = P.call(['pcb', 'via-list', '--fast'] + base, 1200)
    d = P.jl(so) or {}
    return ((d.get('result') or {}).get('vias') or [])


def key(v):
    return (v.get('net'), round(float(v['x']), 2), round(float(v['y']), 2))


def main():
    a = sys.argv[1:]
    board, plan_p = a[0], a[1]
    only = set(a[a.index('--nets') + 1].split(',')) if '--nets' in a else None
    dry = '--dry' in a
    w = P.window()
    if not w:
        log('!! 无窗口')
        return 2
    proj, pcb = P.resolve(board)
    base = ['--doc', pcb, '--project', proj, '--window', w]
    plan = json.load(open(plan_p, encoding='utf-8'))
    want = []
    for e in plan:
        if only and e['net'] not in only:
            continue
        for v in e.get('vias') or []:
            want.append((e['net'], round(float(v[0]), 2), round(float(v[1]), 2)))
    log('%s 计划过孔 %d' % (board, len(want)))
    with eda_lock(timeout=7200, tag='via-add'):
        P.call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                '--skip-version-check', '--window', w], 900)
        time.sleep(1)
        if not P.open_doc_api(pcb, w):
            log('!! 打开文档失败')
            return 3
        have = {key(v) for v in vias_of(base)}
        miss = [t for t in want if t not in have]
        log('%s 已有 %d / 缺 %d' % (board, len(have), len(miss)))
        if not miss:
            return 0
        if dry:
            for t in miss:
                log('   [dry] %s @ %.1f,%.1f' % t)
            return 0
        ok = 0
        for (n, x, y) in miss:
            rc, so = P.call(['pcb', 'via', '--x', str(x), '--y', str(y),
                             '--hole', '12', '--diameter', '24', '--net', n] + base, 600)
            log('   via %-30s @ %.1f,%.1f rc=%s %s'
                % (n, x, y, rc, '' if rc == 0 else (so or '')[-90:].replace('\n', ' ')))
            if rc == 0:
                ok += 1
        P.save_ok(base)
        P.call(['doc', 'reload', '--doc', pcb, '--window', w], 900)
        P.open_doc_api(pcb, w)
        time.sleep(2)
        have2 = {key(v) for v in vias_of(base)}
        left = [t for t in want if t not in have2]
        log('%s 补孔 %d/%d，仍缺 %d %s' % (board, ok, len(miss), len(left), left[:6]))
    return 0 if not left else 4


if __name__ == '__main__':
    raise SystemExit(main())
