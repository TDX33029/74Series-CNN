#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""单调 net-gain rip-up 返修（K135 的通用版，2026-12-06）。

## 来历

来自 tinsel 子代理在 `B08A_FC1_b5` 上的实验（`tinsel_b5_probe/repair_ripup.py`），
实测把该板从 **21 failed 降到 5 failed**（149 网不丢，errors=0），
比 `bad_net_first.py` 的 21→11 更好。主控已独立复算确认。

## 与 `bad_net_first.py` 的本质差别

| | bad_net_first | 本脚本 |
|---|---|---|
| 起点 | 空板整板重布 | **已有的成功计划** |
| 动作 | 换排序 + 全量重跑 | **逐网增量推进** |
| 风险 | 已布好的 1300+ 段被推倒重来 | 只动「失败网 + 封堵它的少数几个网」 |
| 回退 | 换一轮 | **单次尝试粒度回滚**（单调不回退）|

## 算法（三步）

对每个失败网 n：
1. **free**：直接对当前铜（排除 n）布线。成功就提交。
2. **rip**：失败就找出封堵它的网（`blockers_near`，半径 55 mil），
   依次尝试 rip 全部 / 前 2 个 / 第 1 个，重布 n，再把 rip 掉的网重新布回去。
3. **判据**：**只有「布通网数严格增加」才接受**，否则整体回滚。

> ⚠ 必须用**默认 inflation**（K134）：`TRACK=10.5 / PAD=10 / VIA_TRK=22 / VIA_PAD=30`。
> 用收紧值（12/14.5/23）会把通道封死，反而一个都布不通。

## usage

```
repair_grind.py <board> [--from <plan.json>] [--time 3600] [--out <dir>] [--dry]
```

默认起点：`out/<board>/plan_final.json`。
产物写到 `out_grind/<board>/`：`plan_ck_<net>.json` 每布通一个网一个快照，
`plan_grind.json` 最终结果，`grind_log.json` 明细。
"""
import argparse
import json
import math
import os
import sys
import time

import numpy as np

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT = os.path.join(ROOT, '.work_route_20261205/out')
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
GRIND = os.path.join(ROOT, '.work_route_20261205/out_grind')
sys.path.insert(0, os.path.join(ROOT, '.work_b04r_route_20261202/scripts'))

import router_v18 as R          # noqa: E402
import router_neg18 as N        # noqa: E402

RIP_RADIUS = 55.0


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('board')
    ap.add_argument('--from', dest='src', default=None)
    ap.add_argument('--time', type=int, default=3600)
    ap.add_argument('--out', default=None)
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()

    board = a.board
    dump = os.path.join(DUMPS, board + '.json')
    src = a.src or os.path.join(OUT, board, 'plan_final.json')
    if not (os.path.exists(dump) and os.path.exists(src)):
        log('!! 缺 %s' % (dump if not os.path.exists(dump) else src))
        return 2
    od = a.out or os.path.join(GRIND, board)
    os.makedirs(od, exist_ok=True)

    R.ASTAR_W = float(os.environ.get('ROUTE_W', '2.0'))
    CAPS = [int(x) for x in os.environ.get('CAPS', '3000000,8000000').split(',')]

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
    log('%s 起点 %d 网，其中待攻 %d 个' % (board, len(plan_order), len(targets)))
    if not targets:
        log('没有失败网，无需处理')
        return 0
    for n in targets[:10]:
        log('   %s' % n)
    if len(targets) > 10:
        log('   ... 还有 %d 个' % (len(targets) - 10))
    if a.dry:
        return 0

    # ⚠ 排序方向是**长的先**（2026-12-06 实测反直觉）。
    # B08A_FC1_b5 的 11 个失败网：能 free 布通的 6 个 span 全是 2827~3244（长网），
    # 需要 rip 的 5 个 span 是 457~546（短网）。机理：长网有整板空间绕行，
    # 短网两端焊盘被邻近铜局部封死。见 K137。
    targets.sort(key=lambda n: -R.net_span(mm.nets[n]))

    t_start = time.time()
    m = None

    # ── 增量擦除（性能关键）─────────────────────────────────────────────
    # `rebuild()` 要 raster 全部 1500 段，在 rip 循环里每次 3~5 s，
    # 26 块板 × 11 网 × 3 档根本跑不完。
    # 这里改成「按线段 bbox 内的 netid 判定后清零」：
    #   * 只擦 `netarr == 该网 nid` 的格子（别的网还占着的格子不能动）
    #   * 只在该线段自己的 bbox 内动，绝不越界
    # 语义与 raster_seg 完全对称，因为 raster_seg 就是「bbox 内 distance<=inflate
    # 的格子置 True、netarr 写 nid」。

    def rebuild():
        """全板重建 masks（只在初始化时用一次）。"""
        nonlocal m
        m = R.build_masks(mm)
        for n, e in state.items():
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
        return m

    def _cells(li, x1, y1, x2, y2, inflate):
        bb = R.cells_bbox(min(x1, x2) - inflate, max(x1, x2) + inflate,
                          min(y1, y2) - inflate, max(y1, y2) + inflate)
        if bb is None:
            return None
        ix0, ix1, iy0, iy1 = bb
        xs = np.arange(ix0, ix1 + 1) * R.STEP
        ys = np.arange(iy0, iy1 + 1) * R.STEP
        X, Y = np.meshgrid(xs, ys)
        L = math.hypot(x2 - x1, y2 - y1)
        if L < 1e-9:
            d = np.hypot(X - x1, Y - y1)
        else:
            ux, uy = (x2 - x1) / L, (y2 - y1) / L
            t = np.clip((X - x1) * ux + (Y - y1) * uy, 0, L)
            d = np.hypot(X - (x1 + ux * t), Y - (y1 + uy * t))
        return bb, (d <= inflate)

    def _clear_seg(mask, netarr, x1, y1, x2, y2, inflate, nid):
        got = _cells(0, x1, y1, x2, y2, inflate)
        if got is None:
            return
        (ix0, ix1, iy0, iy1), inside = got
        sub = mask[iy0:iy1 + 1, ix0:ix1 + 1]
        na = netarr[iy0:iy1 + 1, ix0:ix1 + 1]
        sub[inside & (na == nid)] = False
        na[inside & (na == nid)] = -99

    def _clear_disc(mask, netarr, x, y, inflate, nid):
        got = _cells(0, x, y, x, y, inflate)
        if got is None:
            return
        (ix0, ix1, iy0, iy1), inside = got
        sub = mask[iy0:iy1 + 1, ix0:ix1 + 1]
        na = netarr[iy0:iy1 + 1, ix0:ix1 + 1]
        sub[inside & (na == nid)] = False
        na[inside & (na == nid)] = -99

    def unmark(n):
        e = state[n]
        k = mm.net_id[n]
        for (li, x1, y1, x2, y2) in e['segs']:
            _clear_seg(m['trk'][li], m['trk_net'][li], x1, y1, x2, y2,
                       R.TRACK_INFLATE, k)
            _clear_seg(m['via_trk'][li], m['via_trk_net'][li], x1, y1, x2, y2,
                       R.VIA_TRK_INFLATE, k)
        for (x, y) in e['vias']:
            _clear_disc(m['via'], m['via_net'], x, y, R.VIA_VIA_INFLATE, k)
            for li in range(R.NL):
                _clear_disc(m['trk'][li], m['trk_net'][li], x, y, R.VIA_TRK_INFLATE, k)
                _clear_disc(m['via_trk'][li], m['via_trk_net'][li], x, y,
                            R.VIA_TRK_INFLATE, k)

    def commit(n, segs, vias):
        state[n] = dict(segs=list(segs), vias=list(vias))
        k = mm.net_id[n]
        for (li, x1, y1, x2, y2) in segs:
            R.raster_seg(m['trk'][li], m['trk_net'][li], x1, y1, x2, y2,
                         R.TRACK_INFLATE, k)
            R.raster_seg(m['via_trk'][li], m['via_trk_net'][li], x1, y1, x2, y2,
                         R.VIA_TRK_INFLATE, k)
        for (x, y) in vias:
            R.mark_via(m, x, y, k)

    def _remark(n):
        """把 state[n] 当前内容重新 raster 进 masks（回滚/恢复时用）。"""
        e = state[n]
        k = mm.net_id[n]
        for (li, x1, y1, x2, y2) in e['segs']:
            R.raster_seg(m['trk'][li], m['trk_net'][li], x1, y1, x2, y2,
                         R.TRACK_INFLATE, k)
            R.raster_seg(m['via_trk'][li], m['via_trk_net'][li], x1, y1, x2, y2,
                         R.VIA_TRK_INFLATE, k)
        for (x, y) in e['vias']:
            R.mark_via(m, x, y, k)
        return m

    def route_net(n):
        nid = mm.net_id[n]
        pins = mm.nets[n]
        edges = [(pins[i], pins[j], d) for i, j, d in R.mst_edges(pins)]
        segs, vias = [], []
        for pa, pb, _d in edges:
            if time.time() - t_start > a.time:
                return None, None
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

    def routed_count():
        return sum(1 for n in state if state[n]['segs'] or state[n]['vias'])

    def emit(tag):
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
        p = os.path.join(od, 'plan_%s.json' % tag)
        json.dump(out, open(p, 'w', encoding='utf-8'), ensure_ascii=False)
        return p

    log('caps=%s w=%s 起始 routed=%d/%d'
        % (CAPS, R.ASTAR_W, routed_count(), len(plan_order)))
    rebuild()
    results = []
    for n in targets:
        if time.time() - t_start > a.time:
            log('时间预算用尽，停止')
            break
        if state[n]['segs']:
            continue
        nt = time.time()
        segs, vias = route_net(n)
        if segs is not None:
            commit(n, segs, vias)
            log('[%s] OK free %d段 %d孔 %.0fs routed=%d'
                % (n.split('/')[-1], len(segs), len(vias), time.time() - nt, routed_count()))
            results.append(dict(net=n, mode='free', ok=True, segs=len(segs),
                                vias=len(vias), secs=round(time.time() - nt, 1)))
            emit('ck_' + n.split('/')[-1])
            continue

        # 自动诊断封堵网（不依赖人工 RIP_HINT）
        bl = set()
        for p in mm.nets[n]:
            bl |= set(N.blockers_near(m, mm, p, RIP_RADIUS, mm.net_id[n], limit=12))
        hint = sorted(x for x in bl if state.get(x, {}).get('segs') and x != n)
        log('[%s] free 失败 %.0fs -> 候选封堵网 %d 个: %s'
            % (n.split('/')[-1], time.time() - nt, len(hint),
               [x.split('/')[-1] for x in hint[:4]]))
        accepted = False
        for rip in (hint, hint[:2], hint[:1]):
            rip = [x for x in rip if state[x]['segs']]
            if not rip:
                continue
            snap = {x: dict(segs=list(state[x]['segs']), vias=list(state[x]['vias']))
                    for x in [n] + rip}
            before = routed_count()
            for x in rip:
                unmark(x)                       # 增量擦（比 rebuild 快百倍）
                state[x] = dict(segs=[], vias=[])
            segs, vias = route_net(n)
            if segs is None:
                for x, s in snap.items():
                    state[x] = s
                for x in rip:
                    if s := state[x]:
                        _remark(x)
                log('  rip %d 个 -> 仍无路径' % len(rip))
                continue
            commit(n, segs, vias)
            lost = []
            for x in sorted(rip, key=lambda y: R.net_span(mm.nets[y])):
                s2, v2 = route_net(x)
                if s2 is None:
                    lost.append(x)
                else:
                    commit(x, s2, v2)
            after = routed_count()
            log('  rip %d 个 -> %s lost=%s routed %d -> %d %.0fs'
                % (len(rip), 'OK' if not lost else 'PARTIAL',
                   [x.split('/')[-1] for x in lost], before, after, time.time() - nt))
            if not lost and after > before:
                results.append(dict(net=n, mode='rip', ripped=rip, ok=True,
                                    segs=len(segs), vias=len(vias),
                                    secs=round(time.time() - nt, 1)))
                emit('ck_' + n.split('/')[-1])
                accepted = True
                break
            for x in [n] + rip:
                state[x] = snap[x]
            for x in [n] + rip:
                _remark(x)
            log('  回滚（无净增益）routed=%d' % routed_count())
        if not accepted:
            results.append(dict(net=n, mode='rip', ok=False,
                                secs=round(time.time() - nt, 1)))
            log('[%s] 仍失败 routed=%d' % (n.split('/')[-1], routed_count()))

    p = emit('grind')
    failed = [n for n in plan_order if not state[n]['segs']]
    base_f = sum(1 for e in base if e.get('failed'))
    rec = dict(board=board, src=src, base_failed=base_f, failed=len(failed),
               failed_nets=failed, nets=len(plan_order),
               segs=sum(len(state[n]['segs']) for n in plan_order),
               vias=sum(len(state[n]['vias']) for n in plan_order),
               routed=routed_count(), plan=p, results=results,
               elapsed=round(time.time() - t_start, 1),
               at=time.strftime('%Y-%m-%d %H:%M:%S'))
    json.dump(rec, open(os.path.join(od, 'grind_log.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    log('DONE %s: failed %d -> %d  routed=%d/%d  用时 %.0fs'
        % (board, base_f, len(failed), routed_count(), len(plan_order),
           time.time() - t_start))
    if failed:
        log('仍失败: %s' % [x.split('/')[-1] for x in failed])
    log('产物: %s' % p)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
