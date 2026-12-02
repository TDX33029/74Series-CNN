#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-1 布线器 v6 —— 内层主干通道策略。

为什么改：
  实测 110 个两脚网里只有 18% 能在空板上同层直连。之前所有"小候选折线"
  的做法注定失败 82%，然后退化到网格 A*，产生碎段。
  正确做法：把 6 层当资源，用内层做主干通道。

几何口径（全部实测）：
  * 端点 = 精确焊盘中心（浮点），EDA 才判连通
  * 每段严格 H/V/45°
  * 净空用 geo.Checker（真实规则 + 0.3mil 余量）

流程：
  1. 网按受限程度排序（全 SMD 的、两端异层的先布）
  2. 每对焊盘尝试：
     a. 同层直连
     b. 一孔拉到内层走主干，再一孔回目标层
     c. 两孔（起点附近 + 终点附近）
  3. 全部布完再统一写 EDA（逐条 pcb track，保留浮点）
"""
import json, io, sys, math, argparse, collections, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201')
from geo import Checker, TRACK_W, VIA_R, R_VIA_PAD, R_VIA_TRK, R_VIA_VIA
from verify_plan import pt_pad_dist, pt_seg_dist

A = r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201'
LAYERS = [1, 2, 15, 16, 17, 18]
INNER = [15, 16, 17, 18]
ELL = 1e-6
# 内层主干优先顺序（越大越先给长线用，这里简单轮转）
TRUNK_ORDER = [15, 17, 16, 18]


def legal_seg(x1, y1, x2, y2):
    ax, ay = abs(x2 - x1), abs(y2 - y1)
    return ax < ELL or ay < ELL or abs(ax - ay) < ELL


from functools import lru_cache


@lru_cache(maxsize=200000)
def _paths_cached(p, q):
    return tuple(paths_raw(p, q))


def paths(p, q):
    return _paths_cached(tuple(p), tuple(q))


def paths_raw(p, q):
    """候选折线（严格 H/V/45）。"""
    x1, y1 = p
    x2, y2 = q
    dx, dy = x2 - x1, y2 - y1
    adx, ady = abs(dx), abs(dy)
    out = []

    def add(pts):
        for k in range(len(pts) - 1):
            if not legal_seg(*pts[k], *pts[k + 1]):
                return
            if abs(pts[k][0]-pts[k+1][0]) < ELL and abs(pts[k][1]-pts[k+1][1]) < ELL:
                return
        L = sum(math.hypot(pts[k+1][0]-pts[k][0], pts[k+1][1]-pts[k][1])
                for k in range(len(pts)-1))
        out.append((len(pts)-1, L, pts))

    add([p, q])
    add([p, (x2, y1), q])
    add([p, (x1, y2), q])
    d = min(adx, ady)
    if d > ELL:
        sx, sy = math.copysign(d, dx), math.copysign(d, dy)
        add([p, (x1 + sx, y1 + sy), q])
        add([p, (x2 - sx, y2 - sy), q])
    out.sort(key=lambda t: (t[0], t[1]))
    return out


def clear(ck, net, ly, pts):
    return all(ck.seg_clear(net, ly, pts[t][0], pts[t][1],
                            pts[t+1][0], pts[t+1][1]) for t in range(len(pts)-1))


class R6:
    def __init__(self, model):
        self.m = model
        self.ck = Checker(model)
        self.np = collections.defaultdict(list)
        for c in model['components']:
            for p in c['pads']:
                if p['net']:
                    self.np[p['net']].append(dict(
                        des=c['designator'], pad=p['padNumber'],
                        x=float(p['x']), y=float(p['y']),
                        layer=p['layer'], shape=p['shape'], hole=p['hole']))
        self.fails = collections.OrderedDict()
        # 过孔位置预筛：把全板可用过孔点做成粗网格，避免每次全扫
        self._via_cache = {}

    def pad_layers(self, p):
        return LAYERS[:] if p['layer'] == 12 else [p['layer']]

    # ---------- 过孔候选（粗筛 + 精确验证，带缓存） ----------
    def via_points_near(self, net, cx, cy,
                        radii=(18, 26, 36, 50, 68, 92, 124, 165, 210, 265)):
        key = (net, round(cx), round(cy))
        if key in self._via_cache:
            return self._via_cache[key]
        out = []
        # 第一优先：纯垂直 / 纯水平偏移（绕焊盘最有效）
        dirs = ((0,1),(0,-1),(1,0),(-1,0),(1,1),(1,-1),(-1,1),(-1,-1))
        for r in radii:
            for (ux, uy) in dirs:
                vx, vy = cx + ux*r, cy + uy*r
                if self.via_ok(net, vx, vy):
                    out.append((vx, vy))
            if len(out) >= 20:
                break
        self._via_cache[key] = out
        return out

    def via_ok(self, net, x, y):
        ck = self.ck
        m = VIA_R + 11.8
        if not (ck.x0 + m < x < ck.x1 - m and ck.y0 + m < y < ck.y1 - m):
            return False
        # 用 Checker 的空间格索引做邻域查询
        for p in ck._cand_pads(x, y, x, y, grow=60.0):
            if p['net'] == net:
                continue
            if pt_pad_dist(x, y, p) < VIA_R + R_VIA_PAD + 0.3:
                return False
        for ly in LAYERS:
            for (tn, _, ax, ay, bx, by) in ck._cand_trks(ly, x, y, x, y):
                if tn == net:
                    continue
                if pt_seg_dist(x, y, ax, ay, bx, by) < VIA_R + TRACK_W/2 + R_VIA_TRK + 0.3:
                    return False
        for (vn, vx, vy) in ck.vias:
            if vn == net:
                continue
            if math.hypot(x-vx, y-vy) < 2*VIA_R + R_VIA_VIA + 0.3:
                return False
        return True

    # ---------- 三种连接 ----------
    def same_layer(self, net, pa, pb):
        p, q = (pa['x'], pa['y']), (pb['x'], pb['y'])
        la, lb = self.pad_layers(pa), self.pad_layers(pb)
        for ly in [l for l in la if l in lb]:
            for k, L, pts in paths(p, q):
                if clear(self.ck, net, ly, pts):
                    return ([(ly, pts[t][0], pts[t][1], pts[t+1][0], pts[t+1][1])
                             for t in range(len(pts)-1)], [])
        return None

    def via_route(self, net, pa, pb):
        """pa --la--> va ===mid=== vb --lb--> pb"""
        p, q = (pa['x'], pa['y']), (pb['x'], pb['y'])
        la, lb = self.pad_layers(pa), self.pad_layers(pb)
        vp = self.via_points_near(net, p[0], p[1])
        vq = self.via_points_near(net, q[0], q[1])
        if not vp or not vq:
            return None
        vp = vp[:6]
        vq = vq[:6]
        best = None
        for ly_a in la:
            for (vax, vay) in vp:
                pa_pts = None
                for k, L, pts in paths(p, (vax, vay)):
                    if clear(self.ck, net, ly_a, pts):
                        pa_pts = (L, pts)
                        break
                if pa_pts is None:
                    continue
                for ly_b in lb:
                    for (vbx, vby) in vq:
                        if math.hypot(vbx-vax, vby-vay) < 1e-6:
                            continue
                        qb_pts = None
                        for k, L, pts in paths(q, (vbx, vby)):
                            if clear(self.ck, net, ly_b, pts):
                                qb_pts = (L, pts)
                                break
                        if qb_pts is None:
                            continue
                        mids = []
                        for m in TRUNK_ORDER:
                            if m not in mids:
                                mids.append(m)
                        for m in (ly_a, ly_b):
                            if m not in mids:
                                mids.append(m)
                        for ly_mid in mids:
                            mid_pts = None
                            for k, L, pts in paths((vax, vay), (vbx, vby)):
                                if clear(self.ck, net, ly_mid, pts):
                                    mid_pts = (L, pts)
                                    break
                            if mid_pts is None:
                                continue
                            cost = pa_pts[0] + qb_pts[0] + mid_pts[0]
                            if best is None or cost < best[0]:
                                best = (cost, ly_a, ly_mid, ly_b,
                                        pa_pts[1], mid_pts[1], qb_pts[1],
                                        (vax, vay), (vbx, vby))
                                if cost < 1.6 * (abs(q[0]-p[0]) + abs(q[1]-p[1])):
                                    return self._assemble(best)
        if best is None:
            return None
        return self._assemble(best)

    def _assemble(self, best):
        _, ly_a, ly_mid, ly_b, pa_pts, mid_pts, qb_pts, va, vb = best
        segs = []
        segs += [(ly_a, pa_pts[t][0], pa_pts[t][1], pa_pts[t+1][0], pa_pts[t+1][1])
                 for t in range(len(pa_pts)-1)]
        segs += [(ly_mid, mid_pts[t][0], mid_pts[t][1], mid_pts[t+1][0], mid_pts[t+1][1])
                 for t in range(len(mid_pts)-1)]
        segs += [(ly_b, qb_pts[t][0], qb_pts[t][1], qb_pts[t+1][0], qb_pts[t+1][1])
                 for t in range(len(qb_pts)-1)]
        return segs, [va, vb]

    def pair(self, net, pa, pb):
        r = self.same_layer(net, pa, pb)
        if r:
            return r
        return self.via_route(net, pa, pb)

    def commit(self, net, segs, vias):
        for s in segs:
            self.ck.add_track(net, *s)
        for v in vias:
            self.ck.add_via(net, v[0], v[1])


def order(pins):
    if len(pins) <= 2:
        return list(range(len(pins)))
    rem = list(range(len(pins)))
    rem.sort(key=lambda i: (pins[i]['x'], pins[i]['y']))
    seq = [rem.pop(0)]
    while rem:
        last = pins[seq[-1]]
        rem.sort(key=lambda i: math.hypot(pins[i]['x']-last['x'],
                                          pins[i]['y']-last['y']))
        seq.append(rem.pop(0))
    return seq


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=A + r'\b1_model.json')
    ap.add_argument('--out', default=A + r'\b1_plan_r6.json')
    ap.add_argument('--budget', type=float, default=30.0)
    a = ap.parse_args()

    model = json.load(io.open(a.model, encoding='utf-8'))
    R = R6(model)
    nets = sorted(R.np)

    def rank(n):
        ps = R.np[n]
        smd = sum(1 for p in ps if p['layer'] != 12)
        return (0 if n == '+VLED' else 1, -smd, len(ps), n)
    nets.sort(key=rank)

    plan, t_all = [], time.time()
    ok = fail = 0
    for i, net in enumerate(nets, 1):
        pins = R.np[net]
        seq = order(pins)
        t0 = time.time()
        S, V, why = [], [], None
        for k in range(len(seq)-1):
            if time.time()-t0 > a.budget:
                why = 'budget'
                break
            pa, pb = pins[seq[k]], pins[seq[k+1]]
            g = R.pair(net, pa, pb)
            if g is None:
                why = '%s.%s->%s.%s' % (pa['des'], pa['pad'], pb['des'], pb['pad'])
                break
            S += g[0]; V += g[1]
            R.commit(net, g[0], g[1])
        if why:
            fail += 1
            R.fails[net] = why
            plan.append(dict(net=net, width=TRACK_W, lines=[], vias=[], failed=True))
            print('[%3d/%d] FAIL %-42s %s (%.0fs)' % (i, len(nets), net[:42], why, time.time()-t0), flush=True)
        else:
            ok += 1
            plan.append(dict(net=net, width=TRACK_W,
                             lines=[dict(Layer=l, X1=round(x1,3), Y1=round(y1,3),
                                         X2=round(x2,3), Y2=round(y2,3))
                                    for (l,x1,y1,x2,y2) in S],
                             vias=[[round(x,3), round(y,3)] for (x,y) in V],
                             failed=False))
            print('[%3d/%d] ok   %-42s segs=%-3d vias=%-2d %.1fs'
                  % (i, len(nets), net[:42], len(S), len(V), time.time()-t0), flush=True)

    json.dump(plan, io.open(a.out, 'w', encoding='utf-8'), ensure_ascii=False)
    print('\n[out] %s  ok=%d fail=%d segs=%d vias=%d %.0fs'
          % (a.out, ok, fail, sum(len(e['lines']) for e in plan),
             sum(len(e['vias']) for e in plan), time.time()-t_all))
    for n, w in R.fails.items():
        print('  FAILED:', n, '|', w)


if __name__ == '__main__':
    main()
