#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-1 走线美化后处理：消除阶梯锯齿。

用户反馈：大量波浪形走线，本可一步到位。

策略（对每个网的每条折线链）：
  1. 收集该链的点序列
  2. 用「最简形状」重连相邻点：
       - 直线（共线）           -> 1 段
       - 单拐角 L 形（H+V）      -> 2 段
       - 45° + H/V 两段          -> 2 段
       - 以上都不行才保留原样
  3. 反复迭代直到不再减少段数
"""
import json, io, sys, math
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201')
import router2 as RR

A = r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201'
b = RR.Board(A + r'\b1_model.json')
pad_infl, th_own, body, smd_zone = RR.build_static(b, False)
R = RR.Router(b, pad_infl, th_own, body)
R.smd_zone = smd_zone


def build_ok(plan, exclude_net=None):
    """重建占用（排除指定网自身的铜）。"""
    R.trk[:] = False
    R.trk_net[:] = -2
    R.via_use[:] = False
    R.via_net[:] = -2
    R.via_block[:] = -2
    for e in plan:
        n = e['net']
        if e.get('failed') or n == exclude_net or n not in b.net_id:
            continue
        nid = b.net_id[n]
        for l in e['lines']:
            li = RR.LIDX.get(l['Layer'])
            if li is None:
                continue
            RR.stamp_seg(R.trk, li, l['X1'], l['Y1'], l['X2'], l['Y2'], RR.TRK_INFL, True)
            bb = RR._bbox_cells(min(l['X1'], l['X2']) - RR.TRK_INFL, max(l['X1'], l['X2']) + RR.TRK_INFL,
                                min(l['Y1'], l['Y2']) - RR.TRK_INFL, max(l['Y1'], l['Y2']) + RR.TRK_INFL)
            if bb:
                ix0, ix1, iy0, iy1 = bb
                dd = RR.seg_dist_grid(l['X1'], l['Y1'], l['X2'], l['Y2'], ix0, ix1, iy0, iy1)
                R.trk_net[li, iy0:iy1 + 1, ix0:ix1 + 1][dd <= RR.TRK_INFL] = nid
        for v in e['vias']:
            i_, j_ = int(round(v[1] / RR.STEP)), int(round(v[0] / RR.STEP))
            R.via_use[i_, j_] = True
            R.via_net[i_, j_] = nid
            R.stamp_via_block(nid, i_, j_)


def path_ok(ok, li, pts):
    """折线（每段必须 H/V/45）是否全程可走。"""
    for k in range(len(pts) - 1):
        x1, y1 = pts[k]
        x2, y2 = pts[k + 1]
        dx, dy = abs(x2 - x1), abs(y2 - y1)
        if not (dx < 1e-6 or dy < 1e-6 or abs(dx - dy) < 1e-6):
            return False
        if not RR.seg_ok(ok, li, x1, y1, x2, y2):
            return False
    return True


def candidates(p, q):
    """从 p 到 q 的候选折线，按段数/长度排序（全 H/V/45）。"""
    x1, y1 = p
    x2, y2 = q
    dx, dy = x2 - x1, y2 - y1
    adx, ady = abs(dx), abs(dy)
    out = []

    # 1) 直线（H / V / 45）
    if adx < 1e-6 or ady < 1e-6 or abs(adx - ady) < 1e-6:
        out.append([p, q])
        return out

    # 2) L 形：先 H 后 V / 先 V 后 H  (2 段)
    out.append([p, (x2, y1), q])
    out.append([p, (x1, y2), q])

    # 3) 45° + H/V：先在短边方向走 45°，再水平/垂直
    d = min(adx, ady)
    sx = math.copysign(d, dx)
    sy = math.copysign(d, dy)
    m1 = (x1 + sx, y1 + sy)
    out.append([p, m1, q])
    # 反向：先 H/V 再 45°
    m2 = (x2 - sx, y2 - sy)
    out.append([p, m2, q])
    return out


def beautify_net(plan, e, ok):
    """对单个网尝试用更少段数重连。"""
    nid = b.net_id[e['net']]
    # 按层分组（换层点不变）
    changed = False
    for li in [RR.LIDX[k] for k in (1, 2, 15, 16, 17, 18)]:
        segs = [l for l in e['lines'] if RR.LIDX.get(l['Layer']) == li]
        if len(segs) < 2:
            continue
        # 把段串成点链
        used = [False] * len(segs)
        chains = []
        for i, s in enumerate(segs):
            if used[i]:
                continue
            pts = [(s['X1'], s['Y1']), (s['X2'], s['Y2'])]
            used[i] = True
            grown = True
            while grown:
                grown = False
                for j, t in enumerate(segs):
                    if used[j]:
                        continue
                    a = (t['X1'], t['Y1'])
                    c = (t['X2'], t['Y2'])
                    if abs(pts[-1][0] - a[0]) < 0.5 and abs(pts[-1][1] - a[1]) < 0.5:
                        pts.append(c); used[j] = True; grown = True
                    elif abs(pts[-1][0] - c[0]) < 0.5 and abs(pts[-1][1] - c[1]) < 0.5:
                        pts.append(a); used[j] = True; grown = True
                    elif abs(pts[0][0] - a[0]) < 0.5 and abs(pts[0][1] - a[1]) < 0.5:
                        pts.insert(0, c); used[j] = True; grown = True
                    elif abs(pts[0][0] - c[0]) < 0.5 and abs(pts[0][1] - c[1]) < 0.5:
                        pts.insert(0, a); used[j] = True; grown = True
            chains.append(pts)

        new_segs = []
        for pts in chains:
            # 贪心：从当前点尽量跳到更远的点
            keep = [pts[0]]
            i = 0
            n = len(pts)
            while i < n - 1:
                chosen = None
                for j in range(n - 1, i, -1):
                    for cand in candidates(pts[i], pts[j]):
                        if len(cand) - 1 > 2 and j < n - 1:
                            continue
                        if path_ok(ok, li, cand):
                            chosen = cand
                            break
                    if chosen:
                        break
                if chosen is None:
                    chosen = [pts[i], pts[i + 1]]
                keep.extend(chosen[1:])
                i = n - 1 if chosen[-1] == pts[-1] else pts.index(chosen[-1], i + 1)
            for k in range(len(keep) - 1):
                if abs(keep[k][0] - keep[k + 1][0]) < 0.01 and abs(keep[k][1] - keep[k + 1][1]) < 0.01:
                    continue
                new_segs.append(dict(Layer=RR.LAYERS[li],
                                     X1=round(keep[k][0], 3), Y1=round(keep[k][1], 3),
                                     X2=round(keep[k + 1][0], 3), Y2=round(keep[k + 1][1], 3)))
        if len(new_segs) < len(segs):
            changed = True

    return changed


def main():
    plan = json.load(io.open(A + r'\b1_plan_v21.json', encoding='utf-8'))
    before = sum(len(e['lines']) for e in plan)
    for e in plan:
        if e.get('failed'):
            continue
        build_ok(plan, exclude_net=e['net'])
        ok = R.ok_mask(b.net_id[e['net']])
        beautify_net(plan, e, ok)
    after = sum(len(e['lines']) for e in plan)
    print('segments: %d -> %d (-%d)' % (before, after, before - after))
    json.dump(plan, io.open(A + r'\b1_plan_beauty.json', 'w', encoding='utf-8'), ensure_ascii=False)


if __name__ == '__main__':
    main()
