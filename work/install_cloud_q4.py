#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把云端 q4 作业的 plan_final 装进 out/（四道闸门，主控独立复算）。

闸门（与 install_cloud_v3 一致，E5/G1）：
  G1 网络集合与本地基座一致（无基座时跳过）
  G2 本地 verify_plan 复算 errors == 0
  G3 failed 严格下降（无基座时用 BASELINE 表的实测值）
  G4 所有线段不出板框（负Y板先 y -= H 回移）

负 Y 板（B01/B03-2/B03-3）上传的 dump 是归一化过的，云端计划坐标整体 +H，
安装前必须 `y -= 3228.3465`，否则整块板铜都落在板外。

用法：
  python work/install_cloud_q4.py --dry
  python work/install_cloud_q4.py B03-3_MEMORY B06A_CONV2_b8
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from concurrent.futures import ThreadPoolExecutor

ROOT = 'D:/Document/tempPrj/74Series-CNN'
CL = os.path.join(ROOT, '.work_route_20261205/cloud_out')
OUT = os.path.join(ROOT, '.work_route_20261205/out')
DUMP = os.path.join(ROOT, '.work_route_20261205/dumps')
PWR = os.path.join(ROOT, '.work_route_20261205/q4_power')
VERIFY = os.path.join(ROOT, '.work_b04r_route_20261202/scripts/verify_plan.py')
TS = time.strftime('%Y%m%d_%H%M%S')
BAKD = os.path.join(ROOT, '.work_route_20261205/out_bak_q4_' + TS)
TMP = os.path.join(ROOT, '.work_route_20261205/tmp_install_q4')
W, H = 3937.008, 3228.3465

NEG_Y = {'B01_SUPERVISOR', 'B03-2_MEMORY', 'B03-3_MEMORY'}
# 没有本地计划基座时的实测残网数（来自真实 DRC / 上轮报告）
BASELINE = {'B03-3_MEMORY': 5, 'B04R_CONV1-5': 7,
            'B04R_CONV1-2': 24, 'B04R_CONV1-8': 12, 'B01_SUPERVISOR': 0}


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = min(k for k in (s.find('{'), s.find('[')) if k >= 0)
    return json.JSONDecoder().raw_decode(s[i:])[0]


def nfailed(plan):
    return sum(1 for e in plan if e.get('failed'))


def dump_of(b):
    for c in (os.path.join(DUMP, b + '.json'), os.path.join(DUMP, b + '.norm.json'),
              os.path.join(PWR, b, 'dump_clean_0.json'),
              os.path.join(PWR, b, 'dump_0.json')):
        if os.path.exists(c):
            return c
    return None


def shift_plan(plan, dy):
    for e in plan:
        for ln in e.get('lines') or []:
            for k in ('Y1', 'Y2'):
                if k in ln:
                    ln[k] = float(ln[k]) + dy
        for v in e.get('vias') or []:
            if len(v) >= 2:
                v[1] = float(v[1]) + dy
    return plan


def in_board(plan, b=''):
    lo, hi = (-H - 1, 1) if b in NEG_Y else (-1, H + 1)
    bad = 0
    for e in plan:
        for ln in e.get('lines') or []:
            for x, y in ((ln.get('X1'), ln.get('Y1')), (ln.get('X2'), ln.get('Y2'))):
                if x is None or y is None:
                    continue
                if not (-1 <= float(x) <= W + 1 and lo <= float(y) <= hi):
                    bad += 1
    return bad


def snap45(plan):
    """把「本应 45° 但差 ~0.001 mil」的斜段吸附成精确 45°。

    云端计划在归一化坐标系里生成，回移 H 之后部分斜段出现 0.0009 mil 级误差，
    verify_plan 的 non-45 判据（容差 1e-6）会把整块板判成 272 个错误。
    吸附量 ≤0.01 mil，对几何无实际影响。
    """
    n = 0
    for e in plan:
        for ln in e.get('lines') or []:
            try:
                x1, y1 = float(ln['X1']), float(ln['Y1'])
                x2, y2 = float(ln['X2']), float(ln['Y2'])
            except Exception:
                continue
            dx, dy = x2 - x1, y2 - y1
            if dx == 0 or dy == 0:
                continue
            if abs(abs(dx) - abs(dy)) <= 0.01:
                ln['Y2'] = y1 + (1 if dy > 0 else -1) * abs(dx)
                n += 1
    return n


def prep(b):
    """取云端计划：写出「归一化版」（供本地复算）与「回移版」（供安装）。

    负 Y 板必须在归一化坐标系里复算 —— verify_plan 的板边判据按 0..H 算，
    直接喂负 Y 坐标会把 65 个靠近 y=-3228 的过孔误判成「出板边」。
    """
    src = os.path.join(CL, b, 'plan_final.json')
    plan = jl(src)
    d = os.path.join(TMP, b)
    os.makedirs(d, exist_ok=True)
    snap45(plan)
    pn = os.path.join(d, 'plan_norm.json')
    json.dump(plan, open(pn, 'w', encoding='utf-8'), ensure_ascii=False)
    if b in NEG_Y:
        plan = jl(src)
        shift_plan(plan, -H)
        snap45(plan)
    p = os.path.join(d, 'plan.json')
    json.dump(plan, open(p, 'w', encoding='utf-8'), ensure_ascii=False)
    return plan, p, pn


def verify(b, plan_path):
    os.makedirs(TMP, exist_ok=True)
    rp = os.path.join(TMP, b + '.verdict.json')
    if os.path.exists(rp):
        os.remove(rp)
    if b in NEG_Y:
        dmp = os.path.join(DUMP, b + '.norm.json')
        plan_path = os.path.join(TMP, b, 'plan_norm.json')
    else:
        dmp = dump_of(b)
    if not dmp or not os.path.exists(dmp):
        return None
    try:
        subprocess.run([sys.executable, VERIFY, '--dump', dmp,
                        '--plan', plan_path, '--out', rp],
                       capture_output=True, timeout=3000,
                       env=dict(os.environ, MSYS_NO_PATHCONV='1'))
    except subprocess.TimeoutExpired:
        return None
    if not os.path.exists(rp):
        return None
    try:
        return len(jl(rp).get('errors') or [])
    except Exception:
        return None


def main():
    a = [x for x in sys.argv[1:] if not x.startswith('--')]
    dry = '--dry' in sys.argv
    boards = a or [b for b in sorted(os.listdir(CL))
                   if os.path.exists(os.path.join(CL, b, 'plan_final.json'))]
    cands = []
    for b in boards:
        src = os.path.join(CL, b, 'plan_final.json')
        if not os.path.exists(src):
            continue
        plan, pp, pn = prep(b)
        n2 = nfailed(plan)
        bp = os.path.join(OUT, b, 'plan_final.json')
        if os.path.exists(bp):
            n0 = nfailed(jl(bp))
        else:
            n0 = BASELINE.get(b, 10 ** 6)
        cands.append((b, n0, n2, pp))

    with ThreadPoolExecutor(max_workers=4) as ex:
        errs = dict(zip([c[0] for c in cands], ex.map(lambda c: verify(c[0], c[3]), cands)))

    print('%-18s %-6s %6s->%-4s %-8s %s' % ('board', 'verdict', 'base', 'new', 'G2err', 'why'))
    rows = []
    for b, n0, n2, pp in cands:
        plan = jl(pp)
        why = []
        bp = os.path.join(OUT, b, 'plan_final.json')
        if os.path.exists(bp):
            if ({e.get('net') for e in plan if e.get('net')} !=
                    {e.get('net') for e in jl(bp) if e.get('net')}):
                why.append('G1网集合')
        e = errs.get(b)
        if e is None:
            why.append('G2未复算')
        elif e != 0:
            why.append('G2err=%s' % e)
        if not (n2 < n0):
            why.append('G3无提升(%s)' % n0)
        bad = in_board(plan, b)
        if bad:
            why.append('G4出界%s' % bad)
        ok = not why
        print('%-18s %-6s %6s->%-4s %-8s %s' % (b, 'PASS' if ok else 'SKIP', n0, n2, e, '|'.join(why)))
        rows.append((b, ok))
        if not ok or dry:
            continue
        od = os.path.join(OUT, b)
        bk = os.path.join(BAKD, b)
        if os.path.exists(od):
            os.makedirs(BAKD, exist_ok=True)
            if not os.path.exists(bk):
                shutil.copytree(od, bk)
        os.makedirs(od, exist_ok=True)
        for junk in ('apply_apply_summary.json', 'apply_plan.json'):
            jp = os.path.join(od, junk)
            if os.path.exists(jp):
                os.remove(jp)
        shutil.copy2(pp, os.path.join(od, 'plan_final.json'))
    okn = sum(1 for _b, o in rows if o)
    print('安装 %d/%d 块（%s）' % (okn, len(rows), 'dry' if dry else 'written'))
    if not dry and okn:
        print('备份目录', BAKD)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
