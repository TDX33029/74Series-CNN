# -*- coding: utf-8 -*-
"""局部重布：把「挡住残网的网」也放进 `--only`，让路由器真的能 rip。

## 为什么之前 rip 不了（2026-12-07 定位）

`router_neg18.py:248` 有一句：

    if onlyset is not None:
        bl &= onlyset      # delta 模式只允许 rip 它被允许写的网

我们用 `--only <失败网>` 做返修时，**可 rip 的网集合被裁成那几个失败网本身**，
于是 `blockers_near` 找到的邻居全被过滤掉 → `no rip-able blockers -> stuck`。
实测把 `--rip-radius` 加到 1500、`--rip-max` 加到 64 都毫无变化，就是这个原因。

## 做法

1. 取板上有残网的板，算出每个残网的 pad bbox（外扩 60 mil）
2. 从当前计划里找出**所有与该 bbox 相交的网**（这些才是真正的占道者）
3. `--only` = 残网 ∪ 占道网，`--seed` = 当前计划
4. 路由器就能在目标通道附近 rip 邻居并重新分配

usage: local_repair.py <board> [--radius 60] [--maxonly 80] [--time 900] [--outdir v8_local]
"""
import json
import math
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


def seg_hits_box(x1, y1, x2, y2, box, pad=0.0):
    bx0, by0, bx1, by1 = box
    bx0 -= pad; by0 -= pad; bx1 += pad; by1 += pad
    # 轴对齐线段的简单相交（本工程走线都是 H/V 或 45°，用包围盒近似足够）
    sx0, sx1 = min(x1, x2), max(x1, x2)
    sy0, sy1 = min(y1, y2), max(y1, y2)
    return not (sx1 < bx0 or bx1 < sx0 or sy1 < by0 or by1 < sy0)


def main():
    a = sys.argv[1:]
    b = a[0]
    radius = float(a[a.index('--radius') + 1]) if '--radius' in a else 60.0
    maxonly = int(a[a.index('--maxonly') + 1]) if '--maxonly' in a else 80
    cap = int(a[a.index('--time') + 1]) if '--time' in a else 900
    outd = os.path.join(ROOT, '.work_route_20261205',
                        a[a.index('--outdir') + 1] if '--outdir' in a else 'v8_local')
    os.makedirs(outd, exist_ok=True)
    pp = os.path.join(OUT, b, 'plan_final.json')
    plan = jl(pp)
    failed = [e['net'] for e in plan if e.get('failed')]
    if not failed:
        print('%s 无残网' % b)
        return 0
    dp = jl(os.path.join(DUMP, b + '.json'))
    pads = {}
    for c in dp['components']:
        for p in (c.get('pads') or []):
            n = p.get('net') or ''
            if n:
                pads.setdefault(n, []).append((float(p['x']), float(p['y'])))
    boxes = {}
    for n in failed:
        ps = pads.get(n) or []
        if not ps:
            continue
        xs = [p[0] for p in ps]; ys = [p[1] for p in ps]
        boxes[n] = (min(xs) - radius, min(ys) - radius, max(xs) + radius, max(ys) + radius)
    # 占道网：任何线段落在残网 bbox 内
    blockers = set()
    for e in plan:
        n = e.get('net')
        if not n or n in failed or e.get('failed'):
            continue
        bb = None
        for ln in (e.get('lines') or []):
            pts = ln.get('points')
            if pts:
                seq = [(float(p[0]), float(p[1])) for p in pts]
            elif 'X1' in ln:
                seq = [(float(ln['X1']), float(ln['Y1'])), (float(ln['X2']), float(ln['Y2']))]
            else:
                seq = []
            for i in range(len(seq) - 1):
                (x1, y1), (x2, y2) = seq[i], seq[i + 1]
                for nb, box in boxes.items():
                    if seg_hits_box(x1, y1, x2, y2, box):
                        blockers.add(n)
                        bb = nb
                        break
                if bb:
                    break
            if bb:
                break
    only = sorted(set(failed) | blockers)[:maxonly]
    print('%s 残网 %d，占道网 %d，本次 --only %d' % (b, len(failed), len(blockers), len(only)),
          flush=True)
    op = os.path.join(outd, b + '.only.json')
    json.dump(only, open(op, 'w', encoding='utf-8'))
    outp = os.path.join(outd, b + '.json')
    env = dict(os.environ, MSYS_NO_PATHCONV='1', ROUTE_W='2.0',
               ROUTE_ORDER='short', ROUTE_VIA_PAD_INFLATE='20')
    t0 = time.time()
    r = subprocess.run([sys.executable, R, '--model', os.path.join(DUMP, b + '.json'),
                        '--out', outp, '--report', outp.replace('.json', '.rep.json'),
                        '--seed', pp, '--only', op, '--iters', '3', '--time', str(cap),
                        '--rip-max', '64', '--rip-radius', '1500'],
                       capture_output=True, text=True, encoding='utf-8', errors='replace',
                       env=env, timeout=cap * 2 + 900)
    open(outp.replace('.json', '.log'), 'w', encoding='utf-8').write(
        (r.stdout or '') + (r.stderr or ''))
    if not os.path.exists(outp):
        print('  无产物')
        return 1
    res = jl(outp)
    nf = sum(1 for e in res if e.get('failed'))
    print('  %.0fs：failed %d -> %d' % (time.time() - t0, len(failed), nf), flush=True)
    vp = outp.replace('.json', '.verify.json')
    subprocess.run([sys.executable, V, '--dump', os.path.join(DUMP, b + '.json'),
                    '--plan', outp, '--out', vp],
                   capture_output=True, env=dict(os.environ, MSYS_NO_PATHCONV='1'), timeout=3000)
    print('  离线复算 errors=%s' % (len(jl(vp).get('errors') or []) if os.path.exists(vp) else 'N/A'),
          flush=True)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
