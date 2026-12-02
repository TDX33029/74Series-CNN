#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-1 布线器 v8 —— 走廊驱动（corridor-driven）。

核心洞察（实测）：
  四个内层的可用横向走廊完全相同（TH 焊盘六层全通，所以每层被同样切开）。
  走廊例如 y ∈ [260,440]、[700,880]、[1140,1300]…… 宽约 180 mil。
  => 长距离走线必须"先进走廊，再沿走廊走，再出来"，不能指望任意路径。

流程（每对焊盘）：
  1. 同层直连（最短，优先）
  2. 走廊法：
     a. 焊盘 -> 最近过孔（同层短引出）
     b. 过孔 -> 内层
     c. 在内层沿走廊水平走到目标 x 附近
     d. 过孔回目标层，短引出到焊盘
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
SKIP = ('GND', '+5V')


def _legal(x1, y1, x2, y2):
    ax, ay = abs(x2-x1), abs(y2-y1)
    return ax < ELL or ay < ELL or abs(ax-ay) < ELL


def _raw(p, q):
    x1, y1 = p; x2, y2 = q
    dx, dy = x2-x1, y2-y1
    adx, ady = abs(dx), abs(dy)
    out = []

    def add(pts):
        if len(pts) < 2: return
        for k in range(len(pts)-1):
            if not _legal(*pts[k], *pts[k+1]): return
            if abs(pts[k][0]-pts[k+1][0]) < ELL and abs(pts[k][1]-pts[k+1][1]) < ELL: return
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
    out.sort(key=lambda t: (t[0], t[1]))
    return tuple(out)


@lru_cache(maxsize=400000)
def paths(p, q):
    return _raw(p, q)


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
        self._corr = {}

    @staticmethod
    def layers_of(p):
        return LAYERS[:] if p['layer'] == 12 else [p['layer']]

    def clear(self, net, ly, pts):
        for t in range(len(pts)-1):
            if not self.ck.seg_clear(net, ly, pts[t][0], pts[t][1],
                                     pts[t+1][0], pts[t+1][1]):
                return False
        return True

    def via_ok(self, net, x, y):
        ck = self.ck
        m = VIA_R + 11.8
        if not (ck.x0+m < x < ck.x1-m and ck.y0+m < y < ck.y1-m):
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

    def corridors(self, net):
        """扫描内层可用横向走廊（缓存，只算一次）。"""
        if net in self._corr:
            return self._corr[net]
        runs = []
        y = 60
        cur = None
        while y < 3200:
            ok = self.clear(net, 15, ((240, y), (3700, y)))
            if ok:
                if cur is None:
                    cur = [y, y]
                else:
                    cur[1] = y
            else:
                if cur is not None:
                    runs.append(tuple(cur)); cur = None
            y += 10
        if cur is not None:
            runs.append(tuple(cur))
        runs = [r for r in runs if r[1]-r[0] >= 40]
        self._corr[net] = runs
        return runs

    def spots(self, net, cx, cy, want=10, reach=340):
        key = (net, round(cx,1), round(cy,1), want, reach)
        if key in self._vc:
            return self._vc[key]
        out = []
        step = 20
        r = 18
        while r <= reach:
            n = max(8, int(2*math.pi*r/step))
            for i in range(n):
                a = 2*math.pi*i/n
                vx, vy = cx + r*math.cos(a), cy + r*math.sin(a)
                if self.via_ok(net, vx, vy):
                    out.append((round(vx,2), round(vy,2)))
            if len(out) >= want*2:
                break
            r += step
        out.sort(key=lambda v: math.hypot(v[0]-cx, v[1]-cy))
        out = out[:want]
        self._vc[key] = out
        return out

    # ---------- 方案A：同层 ----------
    def same_layer(self, net, pa, pb):
        p, q = (pa['x'],pa['y']), (pb['x'],pb['y'])
        for ly in [l for l in self.layers_of(pa) if l in self.layers_of(pb)]:
            for k,L,pts in paths(p,q):
                if self.clear(net, ly, pts):
                    return ([(ly, pts[t][0], pts[t][1], pts[t+1][0], pts[t+1][1])
                             for t in range(len(pts)-1)], [])
        return None

    # ---------- 方案B：走廊 ----------
    def corridor_route(self, net, pa, pb):
        p, q = (pa['x'],pa['y']), (pb['x'],pb['y'])
        la, lb = self.layers_of(pa), self.layers_of(pb)
        runs = self.corridors(net)
        if not runs:
            return None
        # 走廊按"到两点中点的距离"排序
        my = (p[1]+q[1])/2
        runs = sorted(runs, key=lambda r: abs((r[0]+r[1])/2 - my))
        for (y0, y1) in runs[:6]:
            for yc in ((y0+y1)/2, y0+12, y1-12):
                for ly_mid in INNER:
                    # p -> (p.x, yc) 同层
                    va_pts = None
                    for ly in la:
                        for k,L,pts in paths(p, (p[0], yc)):
                            if self.clear(net, ly, pts):
                                va_pts = (ly, pts); break
                        if va_pts: break
                    if not va_pts: continue
                    # q -> (q.x, yc) 同层
                    vb_pts = None
                    for ly in lb:
                        for k,L,pts in paths(q, (q[0], yc)):
                            if self.clear(net, ly, pts):
                                vb_pts = (ly, pts); break
                        if vb_pts: break
                    if not vb_pts: continue
                    # 过孔位置：走廊内，垂直线上
                    va = (p[0], yc); vb = (q[0], yc)
                    if not (self.via_ok(net, *va) and self.via_ok(net, *vb)):
                        # 在走廊里挪一点
                        found = None
                        for dx in (0, 16, -16, 32, -32, 50, -50):
                            for dy in (0, 10, -10, 20, -20):
                                t1 = (p[0]+dx, yc+dy); t2 = (q[0]+dx, yc+dy)
                                if self.via_ok(net, *t1) and self.via_ok(net, *t2):
                                    found = (t1, t2); break
                            if found: break
                        if not found: continue
                        va, vb = found
                        # 重算引出
                        va_pts = None
                        for ly in la:
                            for k,L,pts in paths(p, va):
                                if self.clear(net, ly, pts):
                                    va_pts = (ly, pts); break
                            if va_pts: break
                        vb_pts = None
                        for ly in lb:
                            for k,L,pts in paths(q, vb):
                                if self.clear(net, ly, pts):
                                    vb_pts = (ly, pts); break
                            if vb_pts: break
                        if not (va_pts and vb_pts): continue
                    # 中间水平段
                    mid = ((va[0], va[1]), (vb[0], vb[1]))
                    if not self.clear(net, ly_mid, mid):
                        continue
                    segs = []
                    lyA, ptsA = va_pts
                    lyB, ptsB = vb_pts
                    segs += [(lyA, ptsA[t][0], ptsA[t][1], ptsA[t+1][0], ptsA[t+1][1])
                             for t in range(len(ptsA)-1)]
                    segs += [(ly_mid, va[0], va[1], vb[0], vb[1])]
                    segs += [(lyB, ptsB[t][0], ptsB[t][1], ptsB[t+1][0], ptsB[t+1][1])
                             for t in range(len(ptsB)-1)]
                    return segs, [va, vb]
        return None

    def pair(self, net, pa, pb):
        r = self.same_layer(net, pa, pb)
        if r: return r
        return self.corridor_route(net, pa, pb)

    def commit(self, net, segs, vias):
        for s in segs: self.ck.add_track(net, *s)
        for v in vias: self.ck.add_via(net, v[0], v[1])


def order(pins):
    n = len(pins)
    if n <= 2: return list(range(n))
    cx = sum(p['x'] for p in pins)/n; cy = sum(p['y'] for p in pins)/n
    s = max(range(n), key=lambda i: math.hypot(pins[i]['x']-cx, pins[i]['y']-cy))
    rem = [i for i in range(n) if i != s]; seq=[s]
    while rem:
        last = pins[seq[-1]]
        rem.sort(key=lambda i: math.hypot(pins[i]['x']-last['x'], pins[i]['y']-last['y']))
        seq.append(rem.pop(0))
    return seq


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=A + r'\b1_model.json')
    ap.add_argument('--out', default=A + r'\b1_plan_r8.json')
    ap.add_argument('--budget', type=float, default=12.0)
    a = ap.parse_args()
    model = json.load(io.open(a.model, encoding='utf-8'))
    R = Router(model)
    nets = [n for n in R.np if n not in SKIP]

    def span(n):
        ps = R.np[n]
        if len(ps) < 2: return 0
        xs=[p['x'] for p in ps]; ys=[p['y'] for p in ps]
        return (max(xs)-min(xs)) + (max(ys)-min(ys))
    nets.sort(key=lambda n: (-span(n), 0 if n=='+VLED' else 1))

    plan, t_all = [], time.time()
    ok = fail = 0
    for i, net in enumerate(nets, 1):
        pins = R.np[net]; seq = order(pins)
        t0 = time.time(); S, V, why = [], [], None
        for k in range(len(seq)-1):
            if time.time()-t0 > a.budget:
                why = 'budget'; break
            pa, pb = pins[seq[k]], pins[seq[k+1]]
            g = R.pair(net, pa, pb)
            if g is None:
                why = '%s.%s->%s.%s' % (pa['des'],pa['pad'],pb['des'],pb['pad']); break
            S += g[0]; V += g[1]; R.commit(net, g[0], g[1])
        if why:
            fail += 1; R.fails[net]=why
            plan.append(dict(net=net, width=TRACK_W, lines=[], vias=[], failed=True))
            print('[%3d/%d] FAIL %-42s %s (%.0fs)' % (i,len(nets),net[:42],why,time.time()-t0), flush=True)
        else:
            ok += 1
            plan.append(dict(net=net, width=TRACK_W,
                             lines=[dict(Layer=l,X1=round(x1,3),Y1=round(y1,3),
                                         X2=round(x2,3),Y2=round(y2,3))
                                    for (l,x1,y1,x2,y2) in S],
                             vias=[[round(x,3),round(y,3)] for (x,y) in V], failed=False))
            print('[%3d/%d] ok   %-42s segs=%-3d vias=%-2d %.1fs'
                  % (i,len(nets),net[:42],len(S),len(V),time.time()-t0), flush=True)
    json.dump(plan, io.open(a.out,'w',encoding='utf-8'), ensure_ascii=False)
    print('\n[out] %s ok=%d fail=%d segs=%d vias=%d %.0fs'
          % (a.out, ok, fail, sum(len(e['lines']) for e in plan),
             sum(len(e['vias']) for e in plan), time.time()-t_all))
    for n,w in R.fails.items(): print('  FAILED:', n, '|', w)


if __name__ == '__main__':
    main()
