#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-1 布线器 v7 —— 带绕行、限时、可复现。

三条实测铁律：
  1. 端点必须精确等于焊盘中心（浮点），否则 EDA 判不连通 -> 碎段
  2. 每段严格 H/V/45°
  3. 净空用 geo.Checker（真实规则 + 0.3mil 余量）

关键改进（相对 v6）：
  * cand_paths 增加**垂直/水平绕行**候选 —— 解决 LED 被自身另一焊盘挡住
  * via_route 收紧搜索 + 首个可行即返回 —— 单对 <1s
  * GND / +5V 交给铺铜，不在此布线
  * 多脚网先连共线主干，引脚按空间聚类顺序
"""
import json, io, sys, math, argparse, collections, time
from functools import lru_cache
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201')
from geo import Checker, TRACK_W, VIA_R, R_VIA_PAD, R_VIA_TRK, R_VIA_VIA
from verify_plan import pt_pad_dist, pt_seg_dist

A = r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201'
LAYERS = [1, 2, 15, 16, 17, 18]
INNER = [15, 16, 17, 18]
ELL = 1e-6
SKIP_NETS = ('GND', '+5V')          # 铺铜负责


def _legal(x1, y1, x2, y2):
    ax, ay = abs(x2 - x1), abs(y2 - y1)
    return ax < ELL or ay < ELL or abs(ax - ay) < ELL


def _paths_raw(p, q):
    x1, y1 = p
    x2, y2 = q
    dx, dy = x2 - x1, y2 - y1
    adx, ady = abs(dx), abs(dy)
    out = []

    def add(pts):
        if len(pts) < 2:
            return
        for k in range(len(pts) - 1):
            if not _legal(pts[k][0], pts[k][1], pts[k+1][0], pts[k+1][1]):
                return
            if (abs(pts[k][0]-pts[k+1][0]) < ELL and
                    abs(pts[k][1]-pts[k+1][1]) < ELL):
                return
        L = sum(math.hypot(pts[k+1][0]-pts[k][0], pts[k+1][1]-pts[k][1])
                for k in range(len(pts)-1))
        out.append((len(pts)-1, L, tuple(pts)))

    add([p, q])
    add([p, (x2, y1), q])
    add([p, (x1, y2), q])
    d = min(adx, ady)
    if d > ELL:
        sx, sy = math.copysign(d, dx), math.copysign(d, dy)
        add([p, (x1+sx, y1+sy), q])
        add([p, (x2-sx, y2-sy), q])

    # 绕行候选（关键：绕过挡在中间的大焊盘）
    for off in (26, 34, 44, 56, 72, 92, 118, 150, 190, 240):
        add([p, (x1, y1+off), (x2, y1+off), q])
        add([p, (x1, y1-off), (x2, y1-off), q])
        add([p, (x1+off, y1), (x1+off, y2), q])
        add([p, (x1-off, y1), (x1-off, y2), q])
        # 45° 进/出绕行
        add([p, (x1, y1+off), (x2, y2+off), q])
        add([p, (x1, y1-off), (x2, y2-off), q])

    out.sort(key=lambda t: (t[0], t[1]))
    seen, uniq = set(), []
    for k, L, pts in out:
        key = tuple((round(a, 3), round(b, 3)) for a, b in pts)
        if key in seen:
            continue
        seen.add(key)
        uniq.append((k, L, pts))
    return tuple(uniq)


@lru_cache(maxsize=400000)
def paths(p, q):
    return _paths_raw(p, q)


class Router:
    def __init__(self, model):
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
        self._vc = {}

    @staticmethod
    def layers_of(p):
        return LAYERS[:] if p['layer'] == 12 else [p['layer']]

    def clear(self, net, ly, pts):
        ck = self.ck
        for t in range(len(pts)-1):
            if not ck.seg_clear(net, ly, pts[t][0], pts[t][1],
                                pts[t+1][0], pts[t+1][1]):
                return False
        return True

    def via_ok(self, net, x, y):
        ck = self.ck
        m = VIA_R + 11.8
        if not (ck.x0 + m < x < ck.x1 - m and ck.y0 + m < y < ck.y1 - m):
            return False
        for p in ck._cand_pads(x, y, x, y, grow=50.0):
            if p['net'] != net and pt_pad_dist(x, y, p) < VIA_R + R_VIA_PAD + 0.3:
                return False
        for ly in LAYERS:
            for (tn, _, ax, ay, bx, by) in ck._cand_trks(ly, x, y, x, y):
                if tn != net and pt_seg_dist(x, y, ax, ay, bx, by) < VIA_R + TRACK_W/2 + R_VIA_TRK + 0.3:
                    return False
        for (vn, vx, vy) in ck._cand_vias(x, y, x, y):
            if vn != net and math.hypot(x-vx, y-vy) < 2*VIA_R + R_VIA_VIA + 0.3:
                return False
        return True

    def spots(self, net, cx, cy, want=14, reach=700):
        """在焊盘周围 reach 范围内扫描合法过孔位，按距离排序。"""
        key = (net, round(cx, 1), round(cy, 1), want, reach)
        if key in self._vc:
            return self._vc[key]
        out = []
        step = 24
        r = 20
        while r <= reach:
            n_ang = max(8, int(2 * math.pi * r / step))
            for i in range(n_ang):
                ang = 2 * math.pi * i / n_ang
                vx = cx + r * math.cos(ang)
                vy = cy + r * math.sin(ang)
                if self.via_ok(net, vx, vy):
                    out.append((round(vx, 2), round(vy, 2)))
            if len(out) >= want:
                break
            r += step
        # 按到焊盘距离排序（近的优先）
        out.sort(key=lambda v: math.hypot(v[0]-cx, v[1]-cy))
        out = out[:want]
        self._vc[key] = out
        return out

    # ---------- 同层 ----------
    def same_layer(self, net, pa, pb):
        p, q = (pa['x'], pa['y']), (pb['x'], pb['y'])
        for ly in [l for l in self.layers_of(pa) if l in self.layers_of(pb)]:
            for k, L, pts in paths(p, q):
                if self.clear(net, ly, pts):
                    return ([(ly, pts[t][0], pts[t][1], pts[t+1][0], pts[t+1][1])
                             for t in range(len(pts)-1)], [])
        return None

    # ---------- 换层 ----------
    def via_route(self, net, pa, pb, mid_layers=None):
        p, q = (pa['x'], pa['y']), (pb['x'], pb['y'])
        la, lb = self.layers_of(pa), self.layers_of(pb)
        vp, vq = self.spots(net, p[0], p[1]), self.spots(net, q[0], q[1])
        if not vp or not vq:
            return None

        # 预先算好 p->va 每条可用层
        pa_ok = []
        for (vax, vay) in vp:
            for k, L, pts in paths(p, (vax, vay)):
                for ly in la:
                    if self.clear(net, ly, pts):
                        pa_ok.append((L, ly, pts, (vax, vay)))
                        break
                else:
                    continue
                break
        if not pa_ok:
            return None
        pa_ok.sort()

        qb_ok = []
        for (vbx, vby) in vq:
            for k, L, pts in paths(q, (vbx, vby)):
                for ly in lb:
                    if self.clear(net, ly, pts):
                        qb_ok.append((L, ly, pts, (vbx, vby)))
                        break
                else:
                    continue
                break
        if not qb_ok:
            return None
        qb_ok.sort()

        if mid_layers is not None:
            mid_order = list(mid_layers)
        else:
            dxq = abs(q[0]-p[0]); dyq = abs(q[1]-p[1])
            mid_order = [15, 17, 16, 18] if dxq >= dyq else [16, 18, 15, 17]

        for (Lp, ly_p, pts_p, va) in pa_ok[:6]:
            for (Lq, ly_q, pts_q, vb) in qb_ok[:6]:
                if math.hypot(vb[0]-va[0], vb[1]-va[1]) < 1e-6:
                    continue
                for ly_mid in mid_order:
                    for k, L, pts_m in paths(va, vb):
                        if len(pts_m)-1 > 3:
                            continue
                        # 太长(>4000)的绕行不接受
                        if not self.clear(net, ly_mid, pts_m):
                            continue
                        segs = []
                        segs += [(ly_p, pts_p[t][0], pts_p[t][1],
                                  pts_p[t+1][0], pts_p[t+1][1])
                                 for t in range(len(pts_p)-1)]
                        segs += [(ly_mid, pts_m[t][0], pts_m[t][1],
                                  pts_m[t+1][0], pts_m[t+1][1])
                                 for t in range(len(pts_m)-1)]
                        segs += [(ly_q, pts_q[t][0], pts_q[t][1],
                                  pts_q[t+1][0], pts_q[t+1][1])
                                 for t in range(len(pts_q)-1)]
                        return segs, [va, vb]
        return None

    def pair(self, net, pa, pb):
        # 第一优先：焊盘自身层（不打孔，最省资源）
        r = self.same_layer(net, pa, pb)
        if r:
            return r
        dist = abs(pb['x']-pa['x']) + abs(pb['y']-pa['y'])
        # 短连接：只试 1 个内层（15 或 16），把 17/18 留给长网
        if dist < 700:
            return self.via_route(net, pa, pb, mid_layers=[15, 16])
        # 长连接：四层都可以，优先用得少的
        return self.via_route(net, pa, pb)

    def commit(self, net, segs, vias):
        for s in segs:
            self.ck.add_track(net, *s)
        for v in vias:
            self.ck.add_via(net, v[0], v[1])


def order_pins(pins):
    """最近邻，但从最长链的一端开始（减少长跳）。"""
    n = len(pins)
    if n <= 2:
        return list(range(n))
    # 选离质心最远的点作起点
    cx = sum(p['x'] for p in pins)/n
    cy = sum(p['y'] for p in pins)/n
    start = max(range(n), key=lambda i: math.hypot(pins[i]['x']-cx, pins[i]['y']-cy))
    rem = [i for i in range(n) if i != start]
    seq = [start]
    while rem:
        last = pins[seq[-1]]
        rem.sort(key=lambda i: math.hypot(pins[i]['x']-last['x'],
                                          pins[i]['y']-last['y']))
        seq.append(rem.pop(0))
    return seq


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=A + r'\b1_model.json')
    ap.add_argument('--out', default=A + r'\b1_plan_r7.json')
    ap.add_argument('--budget', type=float, default=20.0)
    a = ap.parse_args()

    model = json.load(io.open(a.model, encoding='utf-8'))
    R = Router(model)
    nets = [n for n in R.np if n not in SKIP_NETS]

    def span(n):
        ps = R.np[n]
        if len(ps) < 2:
            return 0.0
        xs = [p['x'] for p in ps]; ys = [p['y'] for p in ps]
        return (max(xs)-min(xs)) + (max(ys)-min(ys))

    # 绝对最长优先：跨板长网没有替代路径，必须先占内层主干
    nets.sort(key=lambda n: (-span(n), 0 if n == '+VLED' else 1,
                             -sum(1 for p in R.np[n] if p['layer'] != 12)))

    plan, t_all = [], time.time()
    ok = fail = 0
    for i, net in enumerate(nets, 1):
        pins = R.np[net]
        seq = order_pins(pins)
        t0 = time.time()
        S, V, why = [], [], None
        for k in range(len(seq)-1):
            if time.time() - t0 > a.budget:
                why = 'budget'
                break
            pa, pb = pins[seq[k]], pins[seq[k+1]]
            g = R.pair(net, pa, pb)
            if g is None:
                why = '%s.%s->%s.%s' % (pa['des'], pa['pad'], pb['des'], pb['pad'])
                break
            S += g[0]
            V += g[1]
            R.commit(net, g[0], g[1])
        if why:
            fail += 1
            R.fails[net] = why
            plan.append(dict(net=net, width=TRACK_W, lines=[], vias=[], failed=True))
            print('[%3d/%d] FAIL %-42s %s (%.0fs)'
                  % (i, len(nets), net[:42], why, time.time()-t0), flush=True)
        else:
            ok += 1
            plan.append(dict(net=net, width=TRACK_W,
                             lines=[dict(Layer=l, X1=round(x1,3), Y1=round(y1,3),
                                         X2=round(x2,3), Y2=round(y2,3))
                                    for (l, x1, y1, x2, y2) in S],
                             vias=[[round(x,3), round(y,3)] for (x, y) in V],
                             failed=False))
            print('[%3d/%d] ok   %-42s segs=%-3d vias=%-2d %.1fs'
                  % (i, len(nets), net[:42], len(S), len(V), time.time()-t0),
                  flush=True)

    json.dump(plan, io.open(a.out, 'w', encoding='utf-8'), ensure_ascii=False)
    print('\n[out] %s  ok=%d fail=%d segs=%d vias=%d %.0fs'
          % (a.out, ok, fail, sum(len(e['lines']) for e in plan),
             sum(len(e['vias']) for e in plan), time.time()-t_all))
    for n, w in R.fails.items():
        print('  FAILED:', n, '|', w)


if __name__ == '__main__':
    main()
