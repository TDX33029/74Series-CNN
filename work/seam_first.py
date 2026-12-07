# -*- coding: utf-8 -*-
"""接缝长网优先：先把跨板长网在空板上布好，再让其余网绕着它们布。

## 实测依据（2026-12-07）

`B08A_FC1_b3` 的 `/B08_S09_FC1/FC_S12_4`（J2_48 → J3_49，2819 mil）：
* 空板 + `--only` 这 2 个网：**66 秒全部布通**（13 段 2 孔）
* 已有 137 网铜的板上再布：`no rip-able blockers -> stuck`
  —— 说明卡住它的是**焊盘之间的缝已被别的走线占满**，而路由器的 blocker
  检测只认可 rip 的网，识别不到「占缝的那几根线」，于是直接放弃。

所以顺序反过来：**空白板上先给长网留出通道**，再布其余网（它们短、灵活，
总能绕开）。这是唯一不需要动布局就能吃掉这批残网的办法。

usage:
  seam_first.py <board> [--time1 900] [--time2 5400] [--outdir v7_local]
"""
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
R = ROOT + '/.work_b04r_route_20261202/scripts/router_neg18.py'
V = ROOT + '/.work_b04r_route_20261202/scripts/verify_plan.py'
DUMP = ROOT + '/.work_route_20261205/dumps'
OUT = ROOT + '/.work_route_20261205/out'


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = min(k for k in (s.find('{'), s.find('[')) if k >= 0)
    return json.JSONDecoder().raw_decode(s[i:])[0]


def run(args, timeout):
    env = dict(os.environ, MSYS_NO_PATHCONV='1', ROUTE_W='2.0',
               ROUTE_ORDER='short', ROUTE_VIA_PAD_INFLATE='20')
    t0 = time.time()
    r = subprocess.run([sys.executable, R] + args, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=env, timeout=timeout)
    return r.returncode, (r.stdout or '') + (r.stderr or ''), time.time() - t0


def main():
    a = sys.argv[1:]
    b = a[0]
    t1 = int(a[a.index('--time1') + 1]) if '--time1' in a else 900
    t2 = int(a[a.index('--time2') + 1]) if '--time2' in a else 5400
    outd = os.path.join(ROOT, '.work_route_20261205',
                        a[a.index('--outdir') + 1] if '--outdir' in a else 'v7_local')
    os.makedirs(outd, exist_ok=True)
    plan = jl(os.path.join(OUT, b, 'plan_final.json'))
    failed = [e['net'] for e in plan if e.get('failed')]
    allnets = [e['net'] for e in plan if e.get('net')]
    others = [n for n in allnets if n not in set(failed)]
    print('%s 现有 failed=%d，其余=%d' % (b, len(failed), len(others)), flush=True)
    if not failed:
        print('无需处理')
        return 0
    mrk = os.path.join(DUMP, b + '.json')
    empty = [{'net': n, 'width': 6.0, 'lines': [], 'vias': [], 'failed': True} for n in allnets]
    ep = os.path.join(outd, b + '.empty.json')
    json.dump(empty, open(ep, 'w', encoding='utf-8'), ensure_ascii=False)
    fp = os.path.join(outd, b + '.first.json')
    json.dump(failed, open(fp, 'w', encoding='utf-8'))
    # 1) 空板上先布长网
    s1 = os.path.join(outd, b + '.s1.json')
    rc, so, dt = run(['--model', mrk, '--out', s1, '--report', s1.replace('.json', '.rep.json'),
                      '--seed', ep, '--only', fp, '--iters', '3', '--time', str(t1),
                      '--rip-max', '24'], timeout=t1 * 2 + 600)
    open(s1.replace('.json', '.log'), 'w', encoding='utf-8').write(so)
    left1 = [e['net'] for e in jl(s1) if e.get('failed')] if os.path.exists(s1) else failed
    print('  阶段1 %.0fs：长网仍失败 %d 个' % (dt, len(left1)), flush=True)
    if not os.path.exists(s1):
        return 1
    # 2) 其余网绕开它们
    op = os.path.join(outd, b + '.others.json')
    json.dump(others, open(op, 'w', encoding='utf-8'))
    s2 = os.path.join(outd, b + '.s2.json')
    rc, so, dt = run(['--model', mrk, '--out', s2, '--report', s2.replace('.json', '.rep.json'),
                      '--seed', s1, '--only', op, '--iters', '3', '--time', str(t2),
                      '--rip-max', '24'], timeout=t2 * 2 + 900)
    open(s2.replace('.json', '.log'), 'w', encoding='utf-8').write(so)
    if not os.path.exists(s2):
        print('  阶段2 无产物')
        return 1
    res = jl(s2)
    nf = sum(1 for e in res if e.get('failed'))
    print('  阶段2 %.0fs：合计 failed=%d（原有 %d）' % (dt, nf, len(failed)), flush=True)
    # 3) 离线复算
    vp = s2.replace('.json', '.verify.json')
    subprocess.run([sys.executable, V, '--dump', mrk, '--plan', s2, '--out', vp],
                   capture_output=True, env=dict(os.environ, MSYS_NO_PATHCONV='1'), timeout=3000)
    errs = len(jl(vp).get('errors') or []) if os.path.exists(vp) else None
    fin = os.path.join(outd, b + '.json')
    json.dump(res, open(fin, 'w', encoding='utf-8'), ensure_ascii=False)
    print('  离线复算 errors=%s；已写 %s' % (errs, fin), flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
