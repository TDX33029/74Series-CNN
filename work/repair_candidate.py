#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把「全布通但有几个间距错误」的计划修成 0 错误（K67 的正确做法）。

背景：`route_board.py` 的评分是 `10*errors + failed`，于是
「14 个网没布 + 0 错误」会赢过「0 个网没布 + 6 个间距错误」。
实测 B08A_FC1_b6 第 4 轮就是 failed=0 / errors=6 —— 前者功能少 14 个网，
后者只差几处间距，当然应该修后者。

流程：读候选计划 → verify → 取犯错网 → rip 掉这些网 → 用收紧的
inflate 单网重布（fix_clearance.attempt）→ 合并 → 复算 → 0/0 才安装。

usage: repair_candidate.py B08A_FC1_b6 <plan.json> [--dest out|out_v2]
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
    cand = a[1]
    dest = OUT1
    if '--dest' in a:
        dest = OUT2 if a[a.index('--dest') + 1] == 'out_v2' else OUT1
    dump = os.path.join(DUMPS, b + '.json')
    od = os.path.join(dest, b)
    ctx = {'dump': dump, 'outdir': od, 'pcb_name': b}
    v = FC.verify(dump, cand, os.path.join(od, 'cand.verify.json'))
    errs = v.get('errors') or []
    failed = v.get('failed') or []
    print('%s 候选：errors=%d failed=%d' % (b, len(errs), len(failed)), flush=True)
    if not errs:
        print('  无需修间距', flush=True)
        return 0
    nets = []
    # verify_plan 的 track-track / via-via 串是 `网A/网B: ...`，而**两个网名自己
    # 都可能含 `/`**（`/B06_S08_CONV2/C2_B1_2`）。所以 `A//B` 这种形态
    # 按 `/` 拆会拆出空串，必须用「已知网名集合」做前缀贪心匹配（K95）。
    plan_nets = {e['net'] for e in json.load(open(cand, encoding='utf-8'))}

    def split_pair(head):
        out = []
        i = 0
        while i < len(head):
            hit = ''
            for n in plan_nets:
                if head.startswith(n, i) and len(n) > len(hit):
                    hit = n
            if hit:
                out.append(hit)
                i += len(hit)
                if i < len(head) and head[i] == '/':
                    i += 1
            else:
                return []
        return out

    for e in errs:
        head = e.split(':')[0].strip()
        got = [head] if head in plan_nets else split_pair(head)
        if not got:
            print('  !! 无法定位错误网: %s' % head, flush=True)
            continue
        for n in got:
            if n in plan_nets and n not in nets:
                nets.append(n)
    print('  犯错网：%s' % nets, flush=True)
    best = None
    # tight 优先：raster 抹掉 ~2-3 mil，14.5/12/23 是实测能落进真实规则的值（K63）
    for tag, pad, trk, vt in [('tight', 12, 14.5, 23), ('mid', 11, 12.0, 22.5),
                              ('loose', 10, 10.5, 22)]:
        got = FC.attempt(ctx, cand, nets, tag, pad, trk, vt)
        if not got:
            continue
        e2, f2, mp = got
        print('  [%s] errors -> %d, failed %d' % (tag, e2, f2), flush=True)
        if best is None or (e2, f2) < (best[0], best[1]):
            best = (e2, f2, mp)
        if e2 == 0:
            break
    if not best:
        print('  返修没有产出', flush=True)
        return 1
    if best[0] != 0:
        print('  返修后仍有 %d 个间距错误，不安装' % best[0], flush=True)
        return 1
    pf = os.path.join(od, 'plan_final.json')
    if os.path.exists(pf):
        shutil.copy2(pf, pf + '.bak_cand')
    shutil.copy2(best[2], pf)
    shutil.copy2(best[2] + '.verify.json', pf + '.verify.json')
    # 安装后必须清掉写板结论，否则 apply_all --skip-done 会跳过这块板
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
    print('  已安装 %s（errors=%d failed=%d）' % (pf, best[0], best[1]), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
