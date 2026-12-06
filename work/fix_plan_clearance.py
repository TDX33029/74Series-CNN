#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按真实规则返修一块板的间距错误（摘网 → 重布 → 复算 → 通过才安装）。

与 `repair_serial.py` 的关键差别：
  * `repair_serial` 只补「**完全没有线**」的网（`if n in pmap: continue`），
    对「有铜但间距不足」的网**直接跳过** —— 所以它对残差无能为力。
  * 本脚本**先把出错网从计划里摘掉**（lines/vias 清空、failed=True），
    再交给 `repair_serial` 在收紧的 inflation 下重布，然后
    `verify_plan` 复算，`errors==0` 才安装。

K63 的真实规则下限（track 宽实测 6 mil）：
    TRACK_INFLATE   >= 3+3+4.02 = 10.02   （返修用 14.5 更保险）
    PAD_INFLATE     >= 3+5.98   =  8.98   （返修用 12）
    VIA_TRK_INFLATE >= 12.01+3+5.98 = 20.99（返修用 23）
    VIA_PAD_INFLATE >= 12.01+5.98   = 17.99（返修用 18.5）
⚠️ 这些收紧值**只能用于单网/少网返修**，整板重布用它们会把 100 mil 连接器
   焊盘之间的 50 mil 缝封死（K63 反向注意）。

usage: fix_plan_clearance.py <board> [--time 900] [--dry]
"""
import json
import os
import re
import shutil
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT = os.path.join(ROOT, '.work_route_20261205/out')
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
VERIFY = os.path.join(ROOT, '.work_b04r_route_20261202/scripts/verify_plan.py')
REPAIR = os.path.join(ROOT, 'work/repair_serial.py')
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def verify(dump, plan, out, timeout=3600):
    subprocess.run([sys.executable, VERIFY, '--dump', dump, '--plan', plan, '--out', out],
                   capture_output=True, env=ENV, timeout=timeout)
    return jl(out) if os.path.exists(out) else {}


def err_nets(errs, plan_nets):
    """从错误串里解析出错的网名。

    K95：网名**自己带 `/`**，所以 `A//B` 是两个网名拼起来的。
    必须用「计划里的真实网名集合」做前缀贪心匹配（长的先试），
    不能用 `head.split('/')`（会碎成空串，一个网都匹配不上）。
    """
    names = sorted(plan_nets, key=len, reverse=True)
    got = []

    def take(s):
        for n in names:
            if s.startswith(n):
                return n, s[len(n):]
        return None, s
    for e in errs:
        head = e.split(':')[0]
        while head:
            if head.startswith('/') and len(got) and got[-1] and head == '/' + got[-1]:
                break
            n, rest = take(head)
            if n is None:
                break
            if n not in got:
                got.append(n)
            if rest.startswith('//'):
                head = rest[2:]
            elif rest.startswith('/'):
                head = rest[1:]
            else:
                break
    return got


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    dry = '--dry' in sys.argv
    tmax = 900
    if '--time' in sys.argv:
        tmax = int(sys.argv[sys.argv.index('--time') + 1])
    if not args:
        log('usage: fix_plan_clearance.py <board>')
        return 2
    board = args[0]
    od = os.path.join(OUT, board)
    plan = os.path.join(od, 'plan_final.json')
    dump = os.path.join(DUMPS, board + '.json')
    for p in (plan, dump):
        if not os.path.exists(p):
            log('!! 缺文件 %s' % p)
            return 2

    pj = json.load(open(plan, encoding='utf-8'))
    plan_nets = {e['net'] for e in pj}
    vp = plan + '.verify_cur.json'
    v = verify(dump, plan, vp)
    errs = v.get('errors') or []
    failed = [e['net'] for e in pj if e.get('failed')]
    log('%s 网 %d 段 %d 孔 %d | 离线 errors=%d failed=%d'
        % (board, len(pj),
           sum(len(e.get('lines') or []) for e in pj),
           sum(len(e.get('vias') or []) for e in pj),
           len(errs), len(failed)))
    if not errs:
        log('  已无间距错误，无需返修')
        return 0
    nets = err_nets(errs, plan_nets)
    if not nets:
        log('!! 无法从错误串定位网名（K95）：')
        for e in errs[:5]:
            log('     %s' % e[:150])
        return 2
    log('  犯错网 %d 个: %s' % (len(nets), nets))
    if dry:
        return 0

    # 摘网：清空 lines/vias，标 failed=True（这样 repair_serial 才会接手）
    ripped = [dict(e, lines=[], vias=[], failed=True) if e['net'] in nets else e
              for e in pj]
    rp = os.path.join(od, 'plan_ripped.json')
    json.dump(ripped, open(rp, 'w', encoding='utf-8'), ensure_ascii=False)
    tp = os.path.join(od, 'targets_fix.json')
    json.dump(sorted(nets), open(tp, 'w', encoding='utf-8'), ensure_ascii=False)

    fixed = os.path.join(od, 'plan_fixed.json')
    if os.path.exists(fixed):
        os.remove(fixed)
    t0 = time.time()
    r = subprocess.run([sys.executable, REPAIR, dump, rp, fixed, tp,
                        '--pad-inflate', '12', '--track-inflate', '14.5',
                        '--via-trk-inflate', '23', '--via-inflate', '18.5'],
                       capture_output=True, text=True, encoding='utf-8',
                       errors='replace', env=ENV, timeout=tmax + 600)
    log('  repair %.0fs rc=%d' % (time.time() - t0, r.returncode))
    for ln in (r.stdout or '').strip().splitlines()[-6:]:
        log('     ' + ln)
    if not os.path.exists(fixed):
        log('!! repair 没产出 plan_fixed.json')
        return 2

    vf = fixed + '.verify.json'
    v2 = verify(dump, fixed, vf)
    e2 = v2.get('errors') or []
    fx = jl(fixed)
    f2 = [e['net'] for e in fx if e.get('failed')]
    log('  repair 产出 %d 网（原计划 %d 网）errors=%d failed=%d'
        % (len(fx), len(pj), len(e2), len(f2)))
    for x in e2[:5]:
        log('     %s' % x[:150])

    # 🚨 `repair_serial` 的输出**只含 pmap**（有 lines 的网），
    # 原计划里 failed / 空线的网会被整批丢掉（2026-12-06 实测：
    # B07A_b2 126 网 → 110 网，丢了 16 个 failed 网）。
    # 所以绝不能直接覆盖，必须**把重布结果合并回原计划**。
    by = {e['net']: e for e in fx}
    merged = []
    for e in pj:
        n = e['net']
        if n in nets:
            merged.append(by.get(n) or e)          # 重布过的网用新结果
        else:
            merged.append(e)                        # 其余原样保留（含 failed）
    mp = os.path.join(od, 'plan_merged.json')
    json.dump(merged, open(mp, 'w', encoding='utf-8'), ensure_ascii=False)
    vm = mp + '.verify.json'
    v3 = verify(dump, mp, vm)
    e3 = v3.get('errors') or []
    log('  合并后 %d 网（含原 failed %d）errors=%d'
        % (len(merged), sum(1 for e in merged if e.get('failed')), len(e3)))

    # 判据：间距必须清零；网数不得少于原计划（防止再丢网）
    if len(e3) == 0 and len(merged) == len(pj):
        shutil.copy2(plan, plan + '.bak_fixclr')
        shutil.copy2(mp, plan)
        shutil.copy2(vm, plan + '.verify.json')
        # 🚨 `route_summary.json` 里的 `errors`/`error_list` 是**选优时的旧值**，
        # `apply_all.py` 的写板闸门是 `if err != 0: skip`（K54），
        # 不更新它 ⇒ 修好了也永远写不进去（2026-12-06 实测：B07A_b2 修到 0，
        # 但 route_summary 还写着 errors=1，于是一直被跳过）。
        rs = os.path.join(od, 'route_summary.json')
        if os.path.exists(rs):
            try:
                r = json.load(open(rs, encoding='utf-8'))
                if isinstance(r, dict):
                    old = r.get('errors')
                    r['errors'] = 0
                    r['error_list'] = []
                    r['fixed_by'] = 'fix_plan_clearance %s' % time.strftime('%Y-%m-%d %H:%M')
                    r['failed'] = sum(1 for e in merged if e.get('failed'))
                    json.dump(r, open(rs, 'w', encoding='utf-8'),
                              ensure_ascii=False, indent=1)
                    log('  已更新 route_summary: errors %s -> 0, failed=%d'
                        % (old, r['failed']))
            except Exception as ex:
                log('  !! 更新 route_summary 失败: %s' % ex)
        sm = os.path.join(od, 'apply_apply_summary.json')
        if os.path.exists(sm):
            os.remove(sm)          # 让写板器重写这一块
        log('  ✅ 已安装（errors 0，网数 %d == 原 %d），已清除 apply summary 待重写'
            % (len(merged), len(pj)))
        return 0
    log('  ❌ 不安装（errors=%d，网数 %d vs 原 %d）' % (len(e3), len(merged), len(pj)))
    return 1


if __name__ == '__main__':
    raise SystemExit(main())
