#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-1 走线拉直（v2）—— 真正写回几何。

用户反馈：拐角处出现大量波浪/阶梯走线，本可一步到位。
实测 v21：3747 段中 1676 段 < 10 mil，中位数 12 mil（典型的 4mil 网格阶梯）。

算法（每个网、每层）：
  1. 把该层线段建成顶点图（顶点坐标四舍五入到 0.5 mil）
  2. 取出所有「两度顶点走廊」= 链（分支点/端点作为链首尾），保持拓扑不变
  3. 对每条链做贪心弦化：从当前点出发，找最远的点 j，
     使得存在一条 ≤2 段的合法折线（直线 / L / 45°+HV / Z）连接，
     且每一段都通过 seg_ok（对**其它网**的铜与焊盘做碰撞检查）
  4. 写回线段；过孔位置不动

安全检查全部走 router3 的 Grid.seg_ok（膨胀 11 mil，比真实 5.01 保守）。
"""
import json, io, sys, math, argparse, collections
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201')
import router3 as R3

A = r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201'
EPS = 0.5


def vkey(x, y):
    return (round(x * 2) / 2.0, round(y * 2) / 2.0)


def build_graph(segs):
    """segs: [(x1,y1,x2,y2)] -> adjacency dict"""
    adj = collections.defaultdict(list)      # v -> [(other, seg_index)]
    for i, (x1, y1, x2, y2) in enumerate(segs):
        a, b = vkey(x1, y1), vkey(x2, y2)
        if a == b:
            continue
        adj[a].append((b, i))
        adj[b].append((a, i))
    return adj


def extract_chains(segs):
    """把线段拆成两度顶点走廊。返回 [[(x,y),...], ...]"""
    adj = build_graph(segs)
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
            if len(adj[nxt]) != 2:       # 端点 / 分支点 -> 链结束
                return pts
            cand = [j for (o, j) in adj[nxt] if not used[j]]
            if not cand:
                return pts
            cur, si = nxt, cand[0]

    # 先从非两度顶点出发（端点、分支点）
    for v, nb in adj.items():
        if len(nb) != 2:
            for (o, si) in nb:
                if not used[si]:
                    chains.append(walk(v, si))
    # 剩下的都是纯环
    for si in range(len(segs)):
        if not used[si]:
            x1, y1, x2, y2 = segs[si]
            chains.append(walk(vkey(x1, y1), si))
    return chains


def legal(pts):
    for k in range(len(pts) - 1):
        ax = abs(pts[k + 1][0] - pts[k][0])
        ay = abs(pts[k + 1][1] - pts[k][1])
        if not (ax < 1e-6 or ay < 1e-6 or abs(ax - ay) < 1e-6):
            return False
    return True


def simplify_chain(g, ok, li, pts, max_chord=None, verbose=False):
    n = len(pts)
    if n < 2:
        return pts
    keep = [pts[0]]
    i = 0
    while i < n - 1:
        chosen = None
        for j in range(n - 1, i, -1):
            if max_chord is not None:
                if math.hypot(pts[j][0] - pts[i][0], pts[j][1] - pts[i][1]) > max_chord:
                    continue
            for k, L, cand in R3.simple_paths(pts[i], pts[j]):
                if len(cand) - 1 > 3:
                    continue
                # 不允许比原路径还啰嗦
                if len(cand) - 1 >= (j - i):
                    continue
                if not legal(cand):
                    continue
                if all(g.seg_ok(ok, li, cand[t][0], cand[t][1],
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
    # 去掉重复点与共线中点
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
    ap.add_argument('--out', default=A + r'\b1_plan_beauty2.json')
    ap.add_argument('--max-chord', type=float, default=1200.0)
    ap.add_argument('--only', default='')
    a = ap.parse_args()

    m = R3.Model(a.model)
    g = R3.Grid(m)
    plan = json.load(io.open(a.plan, encoding='utf-8'))

    print('[load] stamping %d nets into grid ...' % len(plan), flush=True)
    for e in plan:
        n = e['net']
        if n not in m.nid:
            print('  !! net not in model:', n, flush=True)
            continue
        nid = m.nid[n]
        for l in e['lines']:
            li = R3.LIDX.get(l['Layer'])
            if li is None:
                continue
            g.stamp(nid, li, l['X1'], l['Y1'], l['X2'], l['Y2'])
        for v in e['vias']:
            g.stamp_via(nid, v[0], v[1])
    print('[load] done', flush=True)

    only = set(x.strip() for x in a.only.split(',') if x.strip())
    before_tot = sum(len(e['lines']) for e in plan)
    changed_nets = 0

    for idx, e in enumerate(plan):
        if only and e['net'] not in only:
            continue
        if e.get('failed') or not e['lines']:
            continue
        nid = m.nid[e['net']]
        ok = g.ok_mask(nid)
        n0 = len(e['lines'])
        new_lines = []
        by_layer = collections.defaultdict(list)
        for l in e['lines']:
            by_layer[R3.LIDX[l['Layer']]].append(
                (l['X1'], l['Y1'], l['X2'], l['Y2']))
        for li, segs in by_layer.items():
            for pts in extract_chains(segs):
                sp = simplify_chain(g, ok, li, pts, max_chord=a.max_chord)
                for t in range(len(sp) - 1):
                    new_lines.append(dict(Layer=R3.LAYERS[li],
                                          X1=round(sp[t][0], 3), Y1=round(sp[t][1], 3),
                                          X2=round(sp[t + 1][0], 3),
                                          Y2=round(sp[t + 1][1], 3)))
        if len(new_lines) < n0:
            e['lines'] = new_lines
            changed_nets += 1
            print('  %-40s %4d -> %4d' % (e['net'][:40], n0, len(new_lines)), flush=True)

    after_tot = sum(len(e['lines']) for e in plan)
    print('\n[segments] %d -> %d  (-%d, %.1f%%)  nets changed %d'
          % (before_tot, after_tot, before_tot - after_tot,
             100.0 * (before_tot - after_tot) / max(before_tot, 1), changed_nets), flush=True)

    lens = sorted(math.hypot(l['X2'] - l['X1'], l['Y2'] - l['Y1'])
                  for e in plan for l in e['lines'])
    print('[length] <10mil %d  <20mil %d  median %.1f  max %.1f'
          % (sum(1 for x in lens if x < 10), sum(1 for x in lens if x < 20),
             lens[len(lens) // 2], lens[-1]), flush=True)

    json.dump(plan, io.open(a.out, 'w', encoding='utf-8'), ensure_ascii=False)
    print('[out]', a.out, flush=True)


if __name__ == '__main__':
    main()
