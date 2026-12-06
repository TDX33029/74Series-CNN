#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""免费布通筛查（repair_grind 的「第 1 步」单独跑，极快）。

## 为什么单独做这一步

`repair_grind.py` 的完整流程（free → rip → 重布）在单板上要跑几十分钟
（tinsel 实测 b5 用了约 1 小时）。但**很大一部分失败网其实能白拿**：
在已有铜上直接布就通，只是当初整板布线时排在最后、被预算掐断了（K57/K94）。

所以先花几分钟做一次 free-only 扫描：
- 能布通的立刻提交，**零风险、零代价**；
- 布不通的记录下「封堵诊断」，留给后面的完整 grind 或人工判断。

这一步不 rip 任何网，因此永远不会让局面变差 —— 是单调的净增益。

## usage

```
grind_free.py <board> [--from <plan.json>] [--caps 250000,1000000,3000000] [--dry]
```

产物写到 `out_grind_free/<board>/`：`plan_free.json`（结果）、`free_log.json`（明细）。
"""
import argparse
import json
import os
import sys
import time

import numpy as np

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT = os.path.join(ROOT, '.work_route_20261205/out')
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
FREE = os.path.join(ROOT, '.work_route_20261205/out_grind_free')
sys.path.insert(0, os.path.join(ROOT, '.work_b04r_route_20261202/scripts'))

import router_v18 as R          # noqa: E402
import router_neg18 as N        # noqa: E402


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('board')
    ap.add_argument('--from', dest='src', default=None)
    ap.add_argument('--caps', default='250000,1000000,3000000')
    ap.add_argument('--out', default=None)
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()

    board = a.board
    dump = os.path.join(DUMPS, board + '.json')
    src = a.src or os.path.join(OUT, board, 'plan_final.json')
    if not (os.path.exists(dump) and os.path.exists(src)):
        log('!! 缺 %s' % (dump if not os.path.exists(dump) else src))
        return 2
    od = a.out or os.path.join(FREE, board)
    os.makedirs(od, exist_ok=True)

    R.ASTAR_W = float(os.environ.get('ROUTE_W', '2.0'))
    CAPS = [int(x) for x in a.caps.split(',')]

    mm = R.Model(dump)
    base = json.load(open(src, encoding='utf-8'))
    plan_order = [e['net'] for e in base]
    state = {}
    for e in base:
        state[e['net']] = dict(
            segs=[(s['Layer'], s['X1'], s['Y1'], s['X2'], s['Y2'])
                  for s in (e.get('lines') or [])],
            vias=[(float(v[0]), float(v[1])) for v in (e.get('vias') or [])])
    targets = [n for n in plan_order if not state[n]['segs'] and not state[n]['vias']]
    n0 = len(targets)
    log('%s 起点 %d 网，待攻 %d 个（free-only，caps=%s）'
        % (board, len(plan_order), n0, CAPS))
    if not targets:
        log('没有失败网')
        return 0
    if a.dry:
        for n in targets:
            log('   待攻 %s' % n)
        return 0

    # ⚠ 排序方向是**长的先试**，不是短的（2026-12-06 实测反直觉但有理）。
    # B08A_FC1_b5 的 11 个失败网：
    #   能 free 布通的 6 个：span 2929/2929/2929/2929/3244/2827（全是横穿整板的长网）
    #   需要 rip 的 5 个    ：span 546/546/546/457（全是短网）
    # 机理：长网可以用整块板的空余空间绕行；短网的两端焊盘被邻近铜**局部封死**，
    # 绕行空间为零。所以「短=容易」在这里是错的。
    targets.sort(key=lambda n: -R.net_span(mm.nets[n]))

    t_start = time.time()
    m = R.build_masks(mm)
    for n in plan_order:
        e = state[n]
        if not e['segs'] and not e['vias']:
            continue
        k = mm.net_id[n]
        for (li, x1, y1, x2, y2) in e['segs']:
            R.raster_seg(m['trk'][li], m['trk_net'][li], x1, y1, x2, y2,
                         R.TRACK_INFLATE, k)
            R.raster_seg(m['via_trk'][li], m['via_trk_net'][li], x1, y1, x2, y2,
                         R.VIA_TRK_INFLATE, k)
        for (x, y) in e['vias']:
            R.mark_via(m, x, y, k)

    def route_net(n):
        nid = mm.net_id[n]
        pins = mm.nets[n]
        edges = [(pins[i], pins[j], d) for i, j, d in R.mst_edges(pins)]
        segs, vias = [], []
        for pa, pb, _d in edges:
            res = None
            for cap in CAPS:
                R.ROUTE_LIMIT = cap
                res = R.route_edge(mm, m, nid, pa, pb, lambda s: None)
                if res is not None:
                    break
            if res is None:
                return None, None
            segs.extend(res[0])
            vias.extend(res[1])
        return segs, vias

    ok, bad = [], []
    for n in targets:
        nt = time.time()
        segs, vias = route_net(n)
        if segs is not None:
            state[n] = dict(segs=list(segs), vias=list(vias))
            k = mm.net_id[n]
            for (li, x1, y1, x2, y2) in segs:
                R.raster_seg(m['trk'][li], m['trk_net'][li], x1, y1, x2, y2,
                             R.TRACK_INFLATE, k)
                R.raster_seg(m['via_trk'][li], m['via_trk_net'][li], x1, y1, x2, y2,
                             R.VIA_TRK_INFLATE, k)
            for (x, y) in vias:
                R.mark_via(m, x, y, k)
            ok.append(dict(net=n, segs=len(segs), vias=len(vias),
                           secs=round(time.time() - nt, 1)))
            log('[%s] ✅ free 布通 %d段 %d孔 %.0fs'
                % (n.split('/')[-1], len(segs), len(vias), time.time() - nt))
        else:
            # 诊断封堵网，给后面的完整 grind 用
            bl = set()
            for p in mm.nets[n]:
                bl |= set(N.blockers_near(m, mm, p, 55.0, mm.net_id[n], limit=12))
            cand = sorted(x for x in bl if state.get(x, {}).get('segs') and x != n)
            bad.append(dict(net=n, blockers=[x for x in cand],
                            secs=round(time.time() - nt, 1)))
            log('[%s] ❌ free 失败 %.0fs  封堵: %s'
                % (n.split('/')[-1], time.time() - nt,
                   [x.split('/')[-1] for x in cand[:4]]))

    out = []
    for n in plan_order:
        e = state[n]
        if e['segs']:
            out.append(dict(net=n, width=6.0,
                            lines=[dict(Layer=li, X1=round(x1, 3), Y1=round(y1, 3),
                                        X2=round(x2, 3), Y2=round(y2, 3))
                                   for (li, x1, y1, x2, y2) in e['segs']],
                            vias=[[round(x, 3), round(y, 3)] for x, y in e['vias']],
                            failed=False))
        else:
            out.append(dict(net=n, width=6.0, lines=[], vias=[], failed=True))
    p = os.path.join(od, 'plan_free.json')
    json.dump(out, open(p, 'w', encoding='utf-8'), ensure_ascii=False)
    rec = dict(board=board, src=src, nets=len(plan_order),
               base_failed=n0, free_ok=len(ok), failed=len(bad),
               ok=ok, bad=bad, plan=p,
               elapsed=round(time.time() - t_start, 1),
               at=time.strftime('%Y-%m-%d %H:%M:%S'))
    json.dump(rec, open(os.path.join(od, 'free_log.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    log('DONE %s: failed %d -> %d（free 白拿 %d 个）用时 %.0fs'
        % (board, n0, len(bad), len(ok), time.time() - t_start))
    log('产物: %s' % p)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
