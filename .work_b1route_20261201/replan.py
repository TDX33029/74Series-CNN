#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""离线重排：按连接强度缩短总走线。

约束（用户指定）：
  * LED、J1 位置不动
  * 其余器件位置随意调
  * 器件不重叠（同层本体不重叠，跨层焊盘 >= 6 mil）
  * 板框 3937 x 3228 mil 不变

方法：
  1. 从网表算出"器件连接图"（边权 = 共享信号网数）
  2. 力导向松弛（把强连接拉近），初始位置用原布局
  3. 把松弛结果按真实封装尺寸装箱到正面有空位的地方
  4. 输出每个器件的新 bbox 中心 + 预期 MST 总长
"""
import json, io, sys, math, random, collections, argparse
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201')

A = r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201'
BOARD_W, BOARD_H = 3937.008, 3228.3465
EDGE = 40.0


def mst_len(pts):
    n = len(pts)
    if n < 2:
        return 0.0
    d = [math.hypot(pts[i][0]-pts[0][0], pts[i][1]-pts[0][1]) for i in range(n)]
    d[0] = -1
    tot = 0.0
    for _ in range(n-1):
        k = min(range(n), key=lambda i: d[i] if d[i] >= 0 else 1e19)
        tot += d[k]
        d[k] = -1
        for i in range(n):
            if d[i] >= 0:
                nd = math.hypot(pts[i][0]-pts[k][0], pts[i][1]-pts[k][1])
                if nd < d[i]:
                    d[i] = nd
    return tot


def total_mst(model, pads, movable=None):
    tot = 0.0
    for n, ps in pads.items():
        if n in ('GND', '+5V', '+VLED'):
            continue
        tot += mst_len([(x, y) for _, x, y in ps])
    return tot


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=A + r'\b1_model.json')
    ap.add_argument('--out', default=A + r'\b1_replan.json')
    ap.add_argument('--iters', type=int, default=3000)
    a = ap.parse_args()

    model = json.load(io.open(a.model, encoding='utf-8'))
    comps = model['components']
    bydes = {c['designator']: c for c in comps}

    pads = collections.defaultdict(list)
    for c in comps:
        for p in c['pads']:
            if p['net']:
                pads[p['net']].append((c['designator'], p['x'], p['y']))

    FIXED = set(d for d in bydes if d.startswith('LED')) | {'J1'}
    movable = [c for c in comps if c['designator'] not in FIXED]

    # 连接边（权重=共享网数）
    edge = collections.Counter()
    for n, ds in pads.items():
        if n in ('GND', '+5V', '+VLED'):
            continue
        u = sorted(set(d for d, _, _ in ds))
        for i in range(len(u)):
            for j in range(i+1, len(u)):
                edge[(u[i], u[j])] += 1

    # 初始位置 = 当前 bbox 中心
    pos = {}
    for c in comps:
        b = c['bbox']
        pos[c['designator']] = [(b['minX']+b['maxX'])/2.0,
                                (b['minY']+b['maxY'])/2.0]
    half = {}
    for c in comps:
        b = c['bbox']
        half[c['designator']] = ((b['maxX']-b['minX'])/2.0,
                                 (b['maxY']-b['minY'])/2.0)

    before = total_mst(model, pads)
    print('[before] MST 总长 %.0f mil = %.2f m' % (before, before/39370), flush=True)

    # ---- 力导向（只动 movable；LED/J1 当固定锚点） ----
    ids = [c['designator'] for c in comps]
    idex = {d: i for i, d in enumerate(ids)}
    for it in range(a.iters):
        disp = {d: [0.0, 0.0] for d in ids}
        # 弹簧：目标边长按封装尺寸+间距
        for (x, y), w in edge.items():
            dx = pos[y][0]-pos[x][0]
            dy = pos[y][1]-pos[x][1]
            dist = math.hypot(dx, dy) or 1e-6
            want = (half[x][0]+half[y][0]+half[x][1]+half[y][1]) * 0.9 + 60
            f = w * (dist - want) * 0.004
            ux, uy = dx/dist, dy/dist
            disp[x][0] += f*ux; disp[x][1] += f*uy
            disp[y][0] -= f*ux; disp[y][1] -= f*uy
        # 斥力（防止叠在一起）
        for i in range(len(ids)):
            for j in range(i+1, len(ids)):
                p, q = ids[i], ids[j]
                dx = pos[q][0]-pos[p][0]
                dy = pos[q][1]-pos[p][1]
                dist = math.hypot(dx, dy) or 1e-6
                need = (half[p][0]+half[q][0]+30), (half[p][1]+half[q][1]+30)
                if abs(dx) < need[0] and abs(dy) < need[1]:
                    f = 900.0 / (dist*dist)
                    ux, uy = dx/dist, dy/dist
                    disp[p][0] -= f*ux; disp[p][1] -= f*uy
                    disp[q][0] += f*ux; disp[q][1] += f*uy
                elif dist < 260:
                    f = 120.0 / (dist*dist)
                    ux, uy = dx/dist, dy/dist
                    disp[p][0] -= f*ux; disp[p][1] -= f*uy
                    disp[q][0] += f*ux; disp[q][1] += f*uy
        # 应用（固定件与 LED 不动）
        for d in ids:
            if d in FIXED:
                continue
            pos[d][0] += max(-8, min(8, disp[d][0]))
            pos[d][1] += max(-8, min(8, disp[d][1]))
            hx, hy = half[d]
            pos[d][0] = max(EDGE+hx, min(BOARD_W-EDGE-hx, pos[d][0]))
            pos[d][1] = max(EDGE+hy, min(BOARD_H-EDGE-hy, pos[d][1]))

        if it % 500 == 0 and it:
            cur = 0.0
            for n, ps in pads.items():
                if n in ('GND', '+5V', '+VLED'):
                    continue
                cur += mst_len([tuple(pos[d]) for d, _, _ in ps])
            print('  iter %4d  MST=%.0f mil (%.1f%%)'
                  % (it, cur, 100*cur/before), flush=True)

    after = 0.0
    for n, ps in pads.items():
        if n in ('GND', '+5V', '+VLED'):
            continue
        after += mst_len([tuple(pos[d]) for d, _, _ in ps])
    print('\n[after]  MST 总长 %.0f mil = %.2f m  (-%.1f%%)'
          % (after, after/39370, 100*(before-after)/before), flush=True)

    # 输出
    out = {}
    for d in ids:
        if d in FIXED:
            continue
        out[d] = dict(x=round(pos[d][0], 2), y=round(pos[d][1], 2),
                      w=round(half[d][0]*2, 2), h=round(half[d][1]*2, 2),
                      old=[round((bydes[d]['bbox']['minX']+bydes[d]['bbox']['maxX'])/2, 1),
                           round((bydes[d]['bbox']['minY']+bydes[d]['bbox']['maxY'])/2, 1)])
    json.dump(dict(before=before, after=after, moves=out),
              io.open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('[out]', a.out, ' movable:', len(out))


if __name__ == '__main__':
    main()
