#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-1 走线拉直（v3）—— 精确几何 + 真实净空。

对每个网：
  1. 把所有线段（含焊盘端点）建成顶点图
  2. 抽出两度顶点走廊（链）
  3. 贪心弦化：找最远可连点，用 ≤3 段合法折线（直线/L/45°+HV/Z）重接
  4. 每段用 geo.Checker 做真实净空检查（含 0.3mil 余量）
  5. 写回
"""
import json, io, sys, math, argparse, collections
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201')
from geo import Checker, TRACK_W

A = r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201'
LAYERS = [1, 2, 15, 16, 17, 18]


def vkey(x, y):
    return (round(x * 2) / 2.0, round(y * 2) / 2.0)


def extract_chains(segs):
    """segs: [(x1,y1,x2,y2)] -> [[(x,y),...]]；保持拓扑（只走两度顶点）"""
    adj = collections.defaultdict(list)
    for i, (x1, y1, x2, y2) in enumerate(segs):
        a, b = vkey(x1, y1), vkey(x2, y2)
        if a == b:
            continue
        adj[a].append((b, i))
        adj[b].append((a, i))
    used = [False] * len(segs)
    chains = []

    def walk(start, first_seg):
        pts = [start]
        cur, si = start, first_seg
        while True:
            used[si] = True
            x1, y1, x2, y2 = segs[si]
            a, b = vkey(x1, y1), vkey(x2, y2)
            nxt = b if a == cur else a
            pts.append(nxt)
            if len(adj[nxt]) != 2:
                return pts
            cand = [j for (o, j) in adj[nxt] if not used[j]]
            if not cand:
                return pts
            cur, si = nxt, cand[0]

    for v, nb in list(adj.items()):
        if len(nb) != 2:
            for (o, si) in nb:
                if not used[si]:
                    chains.append(walk(v, si))
    for si in range(len(segs)):
        if not used[si]:
            x1, y1, x2, y2 = segs[si]
            chains.append(walk(vkey(x1, y1), si))
    return chains


def simple_paths(p, q, wide=False):
    """p->q 的候选折线（全 H/V/45），按段数+长度排序。"""
    x1, y1 = p
    x2, y2 = q
    dx, dy = x2 - x1, y2 - y1
    adx, ady = abs(dx), abs(dy)
    out = []

    def add(pts):
        for k in range(len(pts) - 1):
            ax = abs(pts[k + 1][0] - pts[k][0])
            ay = abs(pts[k + 1][1] - pts[k][1])
            if not (ax < 1e-6 or ay < 1e-6 or abs(ax - ay) < 1e-6):
                return
        L = sum(math.hypot(pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1])
                for k in range(len(pts) - 1))
        out.append((len(pts) - 1, L, pts))

    if adx < 1e-6 or ady < 1e-6 or abs(adx - ady) < 1e-6:
        add([p, q])
    add([p, (x2, y1), q])
    add([p, (x1, y2), q])
    d = min(adx, ady)
    if d > 1e-6:
        sx, sy = math.copysign(d, dx), math.copysign(d, dy)
        add([p, (x1 + sx, y1 + sy), q])
        add([p, (x2 - sx, y2 - sy), q])
    fr = (0.2, 0.35, 0.5, 0.65, 0.8) if not wide else \
         (0.12, 0.2, 0.28, 0.35, 0.42, 0.5, 0.58, 0.65, 0.72, 0.8, 0.88)
    for f in fr:
        mx = x1 + dx * f
        my = y1 + dy * f
        if abs(mx - x1) > 1e-6:
            add([p, (mx, y1), (mx, y2), q])
        if abs(my - y1) > 1e-6:
            add([p, (x1, my), (x2, my), q])
    out.sort(key=lambda t: (t[0], t[1]))
    seen, uniq = set(), []
    for k, L, pts in out:
        key = tuple(round(v, 2) for pt in pts for v in pt)
        if key in seen:
            continue
        seen.add(key)
        uniq.append((k, L, pts))
    return uniq


def snap_ends_to_pads(pts, padlist, tol=2.0):
    """链首/尾若贴着某焊盘，直接换成焊盘中心——消除网格化带来的 11.3mil 斜段。"""
    if not pts or not padlist:
        return pts
    from verify_plan import pt_pad_dist as _d
    out = list(pts)
    for k in (0, len(out) - 1):
        if len(out) < 2:
            break
        v = out[k]
        best, bd = None, 1e9
        for pd in padlist:
            d = _d(v[0], v[1], pd)
            if d < bd:
                bd, best = d, pd
        if best is not None and bd <= tol + 1e-6:
            out[k] = (best['x'], best['y'])
    return out


def simplify_chain(ck, net, li, pts, max_chord=1500.0, wide=False, locked=None):
    """贪心弦化。返回新点序列。

    locked: 硬锚点集合（落在同网焊盘上的顶点）——弦化不得跨过，
            否则会把焊盘甩掉造成「引脚无铜」。
    """
    n = len(pts)
    if n < 3:
        return pts
    if locked:
        lock_ix = [k for k, p in enumerate(pts) if p in locked]
    else:
        lock_ix = []
    keep = [pts[0]]
    i = 0
    while i < n - 1:
        chosen = None
        for j in range(n - 1, i, -1):
            # 不许跨过硬锚点
            if any(i < k < j for k in lock_ix):
                continue
            span = math.hypot(pts[j][0] - pts[i][0], pts[j][1] - pts[i][1])
            if span > max_chord:
                continue
            for k, L, cand in simple_paths(pts[i], pts[j], wide=wide):
                if k >= (j - i):          # 不比原来的段数少就不换
                    continue
                if all(ck.seg_clear(net, li, cand[t][0], cand[t][1],
                                    cand[t + 1][0], cand[t + 1][1])
                       for t in range(len(cand) - 1)):
                    chosen = (j, cand)
                    break
            if chosen:
                break
        if chosen:
            j, cand = chosen
            keep.extend(cand[1:])
            i = j
        else:
            keep.append(pts[i + 1])
            i += 1
    # 去重
    out = [keep[0]]
    for p in keep[1:]:
        if abs(p[0] - out[-1][0]) < 0.01 and abs(p[1] - out[-1][1]) < 0.01:
            continue
        out.append(p)
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=A + r'\b1_model.json')
    ap.add_argument('--plan', default=A + r'\b1_plan_v21.json')
    ap.add_argument('--out', default=A + r'\b1_plan_beauty3.json')
    ap.add_argument('--max-chord', type=float, default=1500.0)
    ap.add_argument('--passes', type=int, default=2)
    ap.add_argument('--only', default='')
    a = ap.parse_args()

    model = json.load(io.open(a.model, encoding='utf-8'))
    plan = json.load(io.open(a.plan, encoding='utf-8'))
    ck = Checker(model)

    # 每个网的「硬锚点」：所有落在该网焊盘内的顶点
    from verify_plan import pt_pad_dist as _ppd
    net_pads = collections.defaultdict(list)
    for c in model['components']:
        for pd in c['pads']:
            if pd['net']:
                net_pads[pd['net']].append(pd)
    locked = collections.defaultdict(set)
    for e in plan:
        if e.get('failed'):
            continue
        plist = net_pads.get(e['net'], [])
        if not plist:
            continue
        for l in e['lines']:
            for (vx, vy) in ((l['X1'], l['Y1']), (l['X2'], l['Y2'])):
                for pd in plist:
                    if _ppd(vx, vy, pd) <= 2.0:
                        locked[e['net']].add(vkey(vx, vy))
                        break
    only = set(x.strip() for x in a.only.split(',') if x.strip())

    # 先把计划全部灌入检查器（每个网建好、便于互查）
    print('[load] %d nets' % len(plan), flush=True)
    for e in plan:
        if e.get('failed'):
            continue
        for l in e['lines']:
            ck.add_track(e['net'], l['Layer'], l['X1'], l['Y1'], l['X2'], l['Y2'])
        for v in e['vias']:
            ck.add_via(e['net'], v[0], v[1])

    before = sum(len(e['lines']) for e in plan)
    total_cuts = 0

    for pss in range(a.passes):
        cuts = 0
        for e in plan:
            if e.get('failed') or not e['lines']:
                continue
            if only and e['net'] not in only:
                continue
            net = e['net']
            n0 = len(e['lines'])
            new_lines = []
            by_layer = collections.defaultdict(list)
            for l in e['lines']:
                by_layer[l['Layer']].append((l['X1'], l['Y1'], l['X2'], l['Y2']))
            for ly, segs in by_layer.items():
                for pts in extract_chains(segs):
                    pts = snap_ends_to_pads(pts, net_pads.get(net))
                    sp = simplify_chain(ck, net, ly, pts, max_chord=a.max_chord,
                                        locked=locked.get(net))
                    for t in range(len(sp) - 1):
                        new_lines.append(dict(Layer=ly,
                                              X1=round(sp[t][0], 3), Y1=round(sp[t][1], 3),
                                              X2=round(sp[t + 1][0], 3),
                                              Y2=round(sp[t + 1][1], 3)))
            if len(new_lines) < n0:
                for l in e['lines']:
                    pass
                # 先移除旧铜，再加新铜
                trks = [(ee['net'], l['Layer'], l['X1'], l['Y1'], l['X2'], l['Y2'])
                        for ee in plan if not ee.get('failed') and ee['net'] != net
                        for l in ee['lines']]
                vias = [(ee['net'], v[0], v[1]) for ee in plan for v in ee['vias']]
                e['lines'] = new_lines
                trks += [(net, l['Layer'], l['X1'], l['Y1'], l['X2'], l['Y2'])
                         for l in new_lines]
                ck.rebuild(trks, vias)
                cuts += n0 - len(new_lines)
                print('  pass%d %-38s %4d -> %4d' % (pss, net[:38], n0, len(new_lines)),
                      flush=True)
        total_cuts += cuts
        # 重建索引（几何变了）
        trks = [(e['net'], l['Layer'], l['X1'], l['Y1'], l['X2'], l['Y2'])
                for e in plan if not e.get('failed') for l in e['lines']]
        vias = [(e['net'], v[0], v[1]) for e in plan for v in e['vias']]
        ck.rebuild(trks, vias)
        print('[pass %d] cut %d segments' % (pss, cuts), flush=True)
        if cuts == 0:
            break

    after = sum(len(e['lines']) for e in plan)
    lens = sorted(math.hypot(l['X2'] - l['X1'], l['Y2'] - l['Y1'])
                  for e in plan for l in e['lines'])
    print('\n[segments] %d -> %d (-%d, %.1f%%)'
          % (before, after, before - after, 100.0 * (before - after) / max(before, 1)))
    print('[length] <10mil %d  <20mil %d  median %.1f  max %.1f'
          % (sum(1 for x in lens if x < 10), sum(1 for x in lens if x < 20),
             lens[len(lens) // 2], lens[-1]))
    json.dump(plan, io.open(a.out, 'w', encoding='utf-8'), ensure_ascii=False)
    print('[out]', a.out)


if __name__ == '__main__':
    main()
