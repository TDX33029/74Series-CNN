#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-1 精确布线器（v5）—— 干净重写。

核心约束（全部来自实测）：
  1. 端点必须**精确**等于焊盘中心坐标（浮点原值），否则 EDA 判不连通
  2. 每段必须严格 H / V / 45°，否则 EDA 图形异常
  3. 每段必须满足真实净空（geo.Checker，规则取自 dump）

三种连接方式，按代价从低到高：
  A. 同层直连（无过孔）
  B. 单次换层（2 个过孔）
  C. 双次换层（4 个过孔，绕更远）

焊盘可用层：TH 焊盘 6 层全通，SMD 焊盘只有自身层。
"""
import json, io, sys, math, argparse, collections, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201')
from geo import Checker, TRACK_W, VIA_R, R_VIA_PAD, R_VIA_TRK, R_VIA_VIA
from verify_plan import pt_pad_dist, pt_seg_dist

A = r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201'
LAYERS = [1, 2, 15, 16, 17, 18]
ELL = 1e-6


def legal_seg(x1, y1, x2, y2):
    ax, ay = abs(x2 - x1), abs(y2 - y1)
    return ax < ELL or ay < ELL or abs(ax - ay) < ELL


def cand_paths(p, q, extra_mids=()):
    """p->q 候选折线（严格 H/V/45），按 (段数, 长度) 排序。"""
    x1, y1 = p
    x2, y2 = q
    dx, dy = x2 - x1, y2 - y1
    adx, ady = abs(dx), abs(dy)
    out = []

    def add(pts):
        if len(pts) < 2:
            return
        for k in range(len(pts) - 1):
            if not legal_seg(pts[k][0], pts[k][1], pts[k+1][0], pts[k+1][1]):
                return
            if (abs(pts[k][0]-pts[k+1][0]) < ELL and
                    abs(pts[k][1]-pts[k+1][1]) < ELL):
                return
        L = sum(math.hypot(pts[k+1][0]-pts[k][0], pts[k+1][1]-pts[k][1])
                for k in range(len(pts)-1))
        out.append((len(pts)-1, L, pts))

    add([p, q])                                  # 直连
    add([p, (x2, y1), q])                        # L: H 先
    add([p, (x1, y2), q])                        # L: V 先
    d = min(adx, ady)
    if d > ELL:
        sx, sy = math.copysign(d, dx), math.copysign(d, dy)
        add([p, (x1+sx, y1+sy), q])              # 45 先
        add([p, (x2-sx, y2-sy), q])              # 45 后
    for mx in extra_mids:
        add([p, (mx, y1), (mx, y2), q])
    for my in extra_mids:
        add([p, (x1, my), (x2, my), q])

    out.sort(key=lambda t: (t[0], t[1]))
    seen, uniq = set(), []
    for k, L, pts in out:
        key = tuple((round(a, 3), round(b, 3)) for a, b in pts)
        if key in seen:
            continue
        seen.add(key)
        uniq.append((k, L, pts))
    return uniq


def path_clear(ck, net, ly, pts):
    return all(ck.seg_clear(net, ly, pts[t][0], pts[t][1], pts[t+1][0], pts[t+1][1])
               for t in range(len(pts)-1))


class Router:
    def __init__(self, model):
        self.m = model
        self.ck = Checker(model)
        self.net_pads = collections.defaultdict(list)
        for c in model['components']:
            for p in c['pads']:
                if p['net']:
                    self.net_pads[p['net']].append(dict(
                        des=c['designator'], pad=p['padNumber'],
                        x=float(p['x']), y=float(p['y']), layer=p['layer'],
                        shape=p['shape'], hole=p['hole']))
        self.fails = collections.OrderedDict()

    @staticmethod
    def pad_layers(p):
        return LAYERS[:] if p['layer'] == 12 else [p['layer']]

    def via_ok(self, net, x, y):
        ck = self.ck
        m = VIA_R + 11.8
        if not (ck.x0 + m < x < ck.x1 - m and ck.y0 + m < y < ck.y1 - m):
            return False
        for p in ck.pads:
            if p['net'] == net:
                continue
            if pt_pad_dist(x, y, p) < VIA_R + R_VIA_PAD + 0.3:
                return False
        for (tn, ly, ax, ay, bx, by) in ck.tracks:
            if tn == net:
                continue
            if pt_seg_dist(x, y, ax, ay, bx, by) < VIA_R + TRACK_W/2 + R_VIA_TRK + 0.3:
                return False
        for (vn, vx, vy) in ck.vias:
            if vn == net:
                continue
            if math.hypot(x - vx, y - vy) < 2*VIA_R + R_VIA_VIA + 0.3:
                return False
        return True

    def via_spots(self, net, near, limit=90):
        """在 near 点周围找合法过孔位，由近及远。"""
        out, seen = [], set()
        bx, by = near
        for r in (16, 22, 28, 36, 46, 58, 72, 90, 112, 140, 175, 220, 280):
            for (ux, uy) in ((1,0),(-1,0),(0,1),(0,-1),
                             (1,1),(1,-1),(-1,1),(-1,-1)):
                vx, vy = bx + ux*r, by + uy*r
                key = (round(vx, 2), round(vy, 2))
                if key in seen:
                    continue
                seen.add(key)
                if self.via_ok(net, vx, vy):
                    out.append((vx, vy))
                    if len(out) >= limit:
                        return out
        return out

    # ---------- 布线 A: 同层 ----------
    def try_same_layer(self, net, p, q, la, lb):
        for ly in [l for l in la if l in lb]:
            for k, L, pts in cand_paths(p, q):
                if path_clear(self.ck, net, ly, pts):
                    return [(ly, pts[t][0], pts[t][1], pts[t+1][0], pts[t+1][1])
                            for t in range(len(pts)-1)], []
        return None

    # ---------- 布线 B/C: 换层 ----------
    def try_via(self, net, p, q, la, lb, max_vias=2):
        ck = self.ck
        inner = [l for l in LAYERS if l not in (1, 2)]
        spots_p = self.via_spots(net, p)
        spots_q = self.via_spots(net, q)
        if not spots_p or not spots_q:
            return None

        # 2 个过孔：p --(la)--> va --(mid)--> vb --(lb)--> q
        for ly_a in la:
            for (vax, vay) in spots_p:
                pa_pts = None
                for k, L, pts in cand_paths(p, (vax, vay)):
                    if path_clear(ck, net, ly_a, pts):
                        pa_pts = pts
                        break
                if pa_pts is None:
                    continue
                for ly_b in lb:
                    for (vbx, vby) in spots_q:
                        if math.hypot(vbx-vax, vby-vay) < 1e-6:
                            continue
                        qb_pts = None
                        for k, L, pts in cand_paths(q, (vbx, vby)):
                            if path_clear(ck, net, ly_b, pts):
                                qb_pts = pts
                                break
                        if qb_pts is None:
                            continue
                        mids = [ly_a, ly_b] + [l for l in inner if l not in (ly_a, ly_b)]
                        for ly_mid in mids:
                            mid_pts = None
                            for k, L, pts in cand_paths((vax, vay), (vbx, vby)):
                                if path_clear(ck, net, ly_mid, pts):
                                    mid_pts = pts
                                    break
                            if mid_pts is None:
                                continue
                            segs = []
                            segs += [(ly_a, pa_pts[t][0], pa_pts[t][1],
                                      pa_pts[t+1][0], pa_pts[t+1][1])
                                     for t in range(len(pa_pts)-1)]
                            segs += [(ly_mid, mid_pts[t][0], mid_pts[t][1],
                                      mid_pts[t+1][0], mid_pts[t+1][1])
                                     for t in range(len(mid_pts)-1)]
                            segs += [(ly_b, qb_pts[t][0], qb_pts[t][1],
                                      qb_pts[t+1][0], qb_pts[t+1][1])
                                     for t in range(len(qb_pts)-1)]
                            return segs, [(vax, vay), (vbx, vby)]
        return None

    def route_pair(self, net, pa, pb):
        p, q = (pa['x'], pa['y']), (pb['x'], pb['y'])
        la, lb = self.pad_layers(pa), self.pad_layers(pb)
        r = self.try_same_layer(net, p, q, la, lb)
        if r:
            return r
        return self.try_via(net, p, q, la, lb)

    def commit(self, net, segs, vias):
        for (ly, x1, y1, x2, y2) in segs:
            self.ck.add_track(net, ly, x1, y1, x2, y2)
        for (x, y) in vias:
            self.ck.add_via(net, x, y)


def order_pins(pins):
    """最近邻顺序（从最左下的点开始）。"""
    if len(pins) <= 2:
        return list(range(len(pins)))
    rem = list(range(len(pins)))
    rem.sort(key=lambda i: (pins[i]['x'], pins[i]['y']))
    seq = [rem.pop(0)]
    while rem:
        last = pins[seq[-1]]
        rem.sort(key=lambda i: math.hypot(pins[i]['x']-last['x'], pins[i]['y']-last['y']))
        seq.append(rem.pop(0))
    return seq


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=A + r'\b1_model.json')
    ap.add_argument('--out', default=A + r'\b1_plan_r5.json')
    ap.add_argument('--budget', type=float, default=25.0, help='每网秒数')
    ap.add_argument('--only', default='')
    a = ap.parse_args()

    model = json.load(io.open(a.model, encoding='utf-8'))
    R = Router(model)
    only = set(x.strip() for x in a.only.split(',') if x.strip())

    nets = sorted(R.net_pads)
    # 顺序：先少脚、先全 SMD（受限大），+VLED 优先
    def rank(n):
        ps = R.net_pads[n]
        smd = sum(1 for p in ps if p['layer'] != 12)
        return (0 if n == '+VLED' else 1, smd > 0, len(ps), n)
    nets.sort(key=rank)

    plan = []
    ok_n = fail_n = 0
    t_all = time.time()
    for idx, net in enumerate(nets, 1):
        if only and net not in only:
            continue
        pins = R.net_pads[net]
        seq = order_pins(pins)
        t0 = time.time()
        segs_all, vias_all = [], []
        fail = None
        for k in range(len(seq)-1):
            if time.time() - t0 > a.budget:
                fail = 'budget %.0fs' % a.budget
                break
            pa, pb = pins[seq[k]], pins[seq[k+1]]
            got = R.route_pair(net, pa, pb)
            if got is None:
                fail = '%s.%s -> %s.%s' % (pa['des'], pa['pad'], pb['des'], pb['pad'])
                break
            s, v = got
            segs_all += s
            vias_all += v
            R.commit(net, s, v)
        if fail:
            fail_n += 1
            R.fails[net] = fail
            plan.append(dict(net=net, width=TRACK_W, lines=[], vias=[], failed=True))
            print('[%3d/%d] FAIL %-40s %s' % (idx, len(nets), net[:40], fail), flush=True)
        else:
            ok_n += 1
            plan.append(dict(net=net, width=TRACK_W,
                             lines=[dict(Layer=ly, X1=round(x1,3), Y1=round(y1,3),
                                         X2=round(x2,3), Y2=round(y2,3))
                                    for (ly, x1, y1, x2, y2) in segs_all],
                             vias=[[round(x,3), round(y,3)] for (x, y) in vias_all],
                             failed=False))
            print('[%3d/%d] ok   %-40s segs=%-3d vias=%d  %.1fs'
                  % (idx, len(nets), net[:40], len(segs_all), len(vias_all),
                     time.time()-t0), flush=True)

    json.dump(plan, io.open(a.out, 'w', encoding='utf-8'), ensure_ascii=False)
    tl = sum(len(e['lines']) for e in plan)
    tv = sum(len(e['vias']) for e in plan)
    print('\n[out] %s  ok=%d fail=%d  segs=%d vias=%d  %.0fs'
          % (a.out, ok_n, fail_n, tl, tv, time.time()-t_all))
    for n, w in R.fails.items():
        print('  FAILED:', n, '|', w)


if __name__ == '__main__':
    main()
