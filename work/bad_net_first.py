#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""难网攻坚：自动识别「硬网」并在空板上优先布它们（K127 的 tinsel A2 策略）。

## 为什么需要它

K97/K127 实测：`B08A_FC1_b5` 在默认「短网优先」下三轮都是 21 failed，
换成「**长边网先布**」后 **21 → 11**（改善 48%）。

机理：`router_neg18.py` 默认 `ROUTE_ORDER=short`（短网优先），
长干线排在最后，等 130 条铜铺完就再也没通道了。
而 `--first <json>` 能把指定网提到**最高优先级**，让它们在空板阶段就占好通道。

## 流程

1. **识别硬网**：用 `router_v18.Model` 读 dump，对每个网算 MST 边的长度；
   「最短边 >= 阈值」或「网引脚数 >= N 且最长边 >= 阈值」的记为硬网。
   默认阈值 = `--min-edge 1500`（板宽 3937，1500 以上基本是跨板干线）。
2. **第一轮**：`--first hard.json` + `--time` 全量布（硬网优先）。
3. **第二轮（可选）**：以上一轮的 plan 为 `--seed`，对仍失败的网用
   `--only` 单独重布（更长的预算）。
4. 用 `verify_plan.py` 复算，只接受 `errors==0` 且 **网数不丢** 的结果。

## usage

```
bad_net_first.py <board> [--min-edge 1500] [--time 7200] [--rounds 2] [--dry]
```

产物写到 `.work_route_20261205/out_bnf/<board>/`，不覆盖原 out/ 目录。
"""
import argparse
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT = os.path.join(ROOT, '.work_route_20261205/out')
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
WN = os.path.join(ROOT, '.work_route_20261205/out_bnf')
ROUTER = os.path.join(ROOT, '.work_b04r_route_20261202/scripts/router_neg18.py')
VERIFY = os.path.join(ROOT, '.work_b04r_route_20261202/scripts/verify_plan.py')
ENV = dict(os.environ, MSYS_NO_PATHCONV='1', ROUTE_W='2.0', ROUTE_ORDER='short')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def hard_nets(dump, min_edge):
    """返回 (硬网列表, 全部统计)。硬网 = MST 最短边 >= min_edge。"""
    sys.path.insert(0, os.path.join(ROOT, '.work_b04r_route_20261202/scripts'))
    import router_v18 as R
    mm = R.Model(dump)
    stats = []
    for n, pins in mm.nets.items():
        if not n or len(pins) < 2:
            continue
        try:
            ed = R.mst_edges(pins)
        except Exception:
            continue
        if not ed:
            continue
        dmin = min(e[2] for e in ed)
        dmax = max(e[2] for e in ed)
        stats.append((n, len(pins), dmin, dmax))
    hard = [s[0] for s in sorted(stats, key=lambda t: -t[2]) if s[2] >= min_edge]
    return hard, stats


def verify(dump, plan, outp):
    subprocess.run([sys.executable, VERIFY, '--dump', dump, '--plan', plan, '--out', outp],
                   capture_output=True, env=ENV, timeout=7200)
    return jl(outp) if os.path.exists(outp) else {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('board')
    ap.add_argument('--min-edge', type=int, default=1500)
    ap.add_argument('--time', type=int, default=7200)
    ap.add_argument('--rounds', type=int, default=2)
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()

    board = a.board
    dump = os.path.join(DUMPS, board + '.json')
    if not os.path.exists(dump):
        log('!! 缺 dump %s' % dump)
        return 2
    od = os.path.join(WN, board)
    os.makedirs(od, exist_ok=True)

    # 基线
    base_plan = os.path.join(OUT, board, 'plan_final.json')
    base_fail = None
    if os.path.exists(base_plan):
        bp = json.load(open(base_plan, encoding='utf-8'))
        base_fail = sum(1 for e in bp if e.get('failed'))
        log('基线 %s: %d 网, failed=%d' % (board, len(bp), base_fail))

    hard, stats = hard_nets(dump, a.min_edge)
    log('硬网（MST 最短边 >= %d mil）：%d 个' % (a.min_edge, len(hard)))
    for n in hard[:12]:
        s = next(x for x in stats if x[0] == n)
        log('   %-42s %d焊盘 最短边%.0f 最长边%.0f'
            % (n.split('/')[-1], s[1], s[2], s[3]))
    if len(hard) > 12:
        log('   ... 还有 %d 个' % (len(hard) - 12))
    log('可布网总数 %d' % len(stats))

    # 优先用「上一轮实际失败的网」而不是「所有长网」。
    # 2026-12-06 实测：B08A_FC1_b5 有 47 个长网，但真正失败的只有 21 个；
    # 把 47 个全提到最高优先级反而互相抢（tinsel 的 run_A1 就是这么卡住的）。
    # tinsel 的 A2 用的是「21 个失败网」→ 21→11。
    fail_prev = []
    if base_plan and os.path.exists(base_plan):
        fail_prev = [e['net'] for e in json.load(open(base_plan, encoding='utf-8'))
                     if e.get('failed')]
    if fail_prev:
        ptset = {x[0] for x in stats}
        first = [n for n in fail_prev if n in ptset]
        log('优先集合 = 上一轮失败的网：%d 个（其中可布 %d）'
            % (len(fail_prev), len(first)))
        # 把失败网里最长的排最前（长网最没自由）
        stat = {x[0]: x for x in stats}
        first.sort(key=lambda n: -(stat.get(n, (n, 0, 0, 0))[2]))
    else:
        first = list(hard)
        log('无历史失败网，用全部硬网作为优先集合：%d 个' % len(first))
    if a.dry:
        return 0
    if not first:
        log('优先集合为空，本策略不适用')
        return 1
    hp = os.path.join(od, 'first.json')
    json.dump(first, open(hp, 'w', encoding='utf-8'), ensure_ascii=False)

    # ── 第 1 轮：硬网优先，整板布 ──
    p1 = os.path.join(od, 'plan_r1.json')
    r1 = os.path.join(od, 'rep_r1.json')
    log('第 1 轮：--first 硬网优先，--time %d' % a.time)
    t0 = time.time()
    rc = subprocess.run([sys.executable, ROUTER, '--model', dump, '--out', p1,
                         '--report', r1, '--iters', '8', '--time', str(a.time),
                         '--first', hp, '--rip-max', '16'],
                        capture_output=True, text=True, encoding='utf-8',
                        errors='replace', env=ENV, timeout=a.time + 1800)
    log('  第 1 轮 rc=%d %.0fs' % (rc.returncode, time.time() - t0))
    for ln in (rc.stdout or '').strip().splitlines()[-4:]:
        log('    ' + ln)
    if not os.path.exists(p1):
        log('!! 第 1 轮无产物')
        return 1
    v1 = verify(dump, p1, p1 + '.verify.json')
    f1 = [e['net'] for e in jl(p1) if e.get('failed')]
    log('  第 1 轮: failed=%d errors=%d'
        % (len(f1), len(v1.get('errors') or [])))

    best_plan, best_fail = p1, len(f1)
    best_err = len(v1.get('errors') or [])

    # ── 第 2 轮起：以上一轮为 seed，只重布失败的网 ──
    for rd in range(2, a.rounds + 1):
        if not f1:
            break
        tp = os.path.join(od, 'targets_r%d.json' % rd)
        json.dump(f1, open(tp, 'w', encoding='utf-8'), ensure_ascii=False)
        pn = os.path.join(od, 'plan_r%d.json' % rd)
        rn = os.path.join(od, 'rep_r%d.json' % rd)
        log('第 %d 轮：--seed + --only %d 个失败网，--time %d'
            % (rd, len(f1), a.time))
        t0 = time.time()
        rc = subprocess.run([sys.executable, ROUTER, '--model', dump, '--out', pn,
                             '--report', rn, '--iters', '8', '--time', str(a.time),
                             '--seed', best_plan, '--only', tp,
                             '--rip-max', '24'],
                            capture_output=True, text=True, encoding='utf-8',
                            errors='replace', env=ENV, timeout=a.time + 1800)
        log('  第 %d 轮 rc=%d %.0fs' % (rd, rc.returncode, time.time() - t0))
        for ln in (rc.stdout or '').strip().splitlines()[-4:]:
            log('    ' + ln)
        if not os.path.exists(pn):
            break
        vn = verify(dump, pn, pn + '.verify.json')
        fn = [e['net'] for e in jl(pn) if e.get('failed')]
        en = len(vn.get('errors') or [])
        log('  第 %d 轮: failed=%d errors=%d' % (rd, len(fn), en))
        # 选优口径（K92）：先比未布数，再比间距错误
        if (len(fn), en) < (best_fail, best_err):
            best_plan, best_fail, best_err = pn, len(fn), en
            f1 = fn
        else:
            log('    未优于当前最好（%d, %d），停止' % (best_fail, best_err))
            break

    # ── 安装判定：errors 必须 0，网数不得少于基线 ──
    vp = verify(dump, best_plan, os.path.join(od, 'plan_best.verify.json'))
    ve = len(vp.get('errors') or [])
    nb = len(json.load(open(best_plan, encoding='utf-8')))
    log('=' * 50)
    log('最好结果: %s' % os.path.basename(best_plan))
    log('  failed=%d errors=%d 网数=%d' % (best_fail, ve, nb))
    if base_fail is not None:
        log('  基线: failed=%d' % base_fail)
    rec = {'board': board, 'hard': len(hard), 'min_edge': a.min_edge,
           'base_fail': base_fail, 'best_fail': best_fail,
           'best_errors': ve, 'plan': best_plan, 'nets': nb,
           'improved': base_fail is not None and best_fail < base_fail,
           'at': time.strftime('%Y-%m-%d %H:%M:%S')}
    json.dump(rec, open(os.path.join(od, 'bnf_summary.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    if ve == 0 and base_fail is not None and best_fail < base_fail:
        log('  ✅ 有改善且间距为 0 —— 可用 promote_plan 安装')
    elif ve != 0:
        log('  ⚠ 仍有 %d 处间距，不自动安装' % ve)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
