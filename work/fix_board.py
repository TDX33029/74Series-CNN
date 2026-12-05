#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对「已经写进 EDA、但 DRC 还剩几处间距错误」的板做定点返修。

B05A_POOL1_b2 现状（2026-12-05 18:06）：整板重写后 Clearance Error 从 135
降到 3，全是 U5030 附近的行星点：
    DATA4 ↔ RUN   0.47 mil  ×2
    KC4   ↔ D_RUN 3.29 mil  ×1
这类错误用 `fix_clearance.attempt()` 就能修：把犯错的网从计划里 rip 掉，
用收紧的 inflate 单网重布，再合并进整份计划、复算到 0 才安装。
安装后必须让写板器重写这块板（删掉 apply 结论），否则 --skip-done 会跳。

usage: fix_board.py B05A_POOL1_b2 [--dest out] [--dry]
"""
import json
import os
import shutil
import sys

ROOT = 'D:/Document/tempPrj/74Series-CNN'
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, ROOT)
import fix_clearance as FC                                  # noqa: E402

DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
OUT1 = os.path.join(ROOT, '.work_route_20261205/out')
OUT2 = os.path.join(ROOT, '.work_route_20261205/out_v2')


def main():
    a = sys.argv[1:]
    b = a[0]
    dest = OUT1
    if '--dest' in a:
        dest = OUT2 if a[a.index('--dest') + 1] == 'out_v2' else OUT1
    dry = '--dry' in a
    od = os.path.join(dest, b)
    dump = os.path.join(DUMPS, b + '.json')
    pf = os.path.join(od, 'plan_final.json')
    if not os.path.exists(pf):
        print('%s 没有 plan_final' % b)
        return 2
    ctx = {'dump': dump, 'outdir': od, 'pcb_name': b}
    v = FC.verify(dump, pf, os.path.join(od, 'plantime.verify.json'))
    errs = v.get('errors') or []
    failed = v.get('failed') or []
    print('%s 计划离线复算：errors=%d failed=%d' % (b, len(errs), len(failed)), flush=True)
    for e in errs[:8]:
        print('   ', e, flush=True)
    if not errs:
        print('  计划本身 0 错误 —— 板上的间距错误是「写入/引擎」层面，应重写而不是改计划',
              flush=True)
        return 0
    plan_nets = {e['net'] for e in json.load(open(pf, encoding='utf-8'))}
    nets = []
    for e in errs:
        head = e.split(':')[0].strip()
        cands = [head] if head in plan_nets else head.split('/')
        for n in cands:
            if n in plan_nets and n not in nets:
                nets.append(n)
    print('  犯错网：%s' % nets, flush=True)
    if dry:
        return 0
    best = None
    for tag, pad, trk, vt in [('tight', 12, 14.5, 23), ('mid', 11, 12.0, 22.5),
                              ('loose', 10, 10.5, 22)]:
        got = FC.attempt(ctx, pf, nets, 'fb_' + tag, pad, trk, vt)
        if not got:
            continue
        e2, f2, mp = got
        print('  [%s] errors -> %d, failed %d' % (tag, e2, f2), flush=True)
        if best is None or (e2, f2) < (best[0], best[1]):
            best = (e2, f2, mp)
        if e2 == 0:
            break
    if not best or best[0] != 0:
        print('  定点返修没能归零（%s），保留原计划' % (best[0] if best else '无产出'), flush=True)
        return 1
    shutil.copy2(pf, pf + '.bak_fixboard')
    shutil.copy2(best[2], pf)
    shutil.copy2(best[2] + '.verify.json', pf + '.verify.json')
    sp = os.path.join(od, 'apply_apply_summary.json')
    if os.path.exists(sp):
        os.remove(sp)
    s = os.path.join(od, 'route_summary.json')
    try:
        d = json.load(open(s, encoding='utf-8')) if os.path.exists(s) else {}
    except Exception:
        d = {}
    if not isinstance(d, dict):
        d = {}
    d.update(errors=best[0], failed=best[1])
    json.dump(d, open(s, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('  已安装（errors=0 failed=%d），写板器会重写这块板' % best[1], flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
