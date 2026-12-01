#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-1 精确布线器（v4）—— 以焊盘为锚点，端点永不偏移。

与 router3 的根本区别：
  * 不走 4mil 网格。所有端点 = 精确焊盘中心（浮点原值）；
    拐点用可精确表达的坐标（另一端的 x 或 y、或 45° 推得的整数点）。
  * 因此写进 EDA 后端点分毫不差，不会产生 EDA 自动补的碎段。
  * 每段必须严格 H / V / 45°；每段用 geo.Checker 做真实净空检查。

代价：通道利用不如网格 A*，可能有个别网布不通 —— 那就明确报出来，
不假装成功（上次 68 个假 PASS 的教训）。
"""
import json, io, sys, math, argparse, collections, time
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201')
from geo import Checker, TRACK_W, VIA_R, R_VIA_PAD, R_VIA_TRK, R_VIA_VIA

A = r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201'
LAYERS = [1, 2, 15, 16, 17, 18]
EPS = 1e-6


def legal_seg(x1, y1, x2, y2):
    ax, ay = abs(x2 - x1), abs(y2 - y1)
    return ax < EPS or ay < EPS or abs(ax - ay) < EPS


def cand_paths(p, q):
    """p->q 候选折线（严格 H/V/45），按段数、长度排序。"""
    x1, y1 = p
    x2, y2 = q
    dx, dy = x2 - x1, y2 - y1
    adx, ady = abs(dx), abs(dy)
    out = []

    def add(pts):
        for k in range(len(pts) - 1):
            if not legal_seg(pts[k][0], pts[k][1], pts[k+1][0], pts[k+1][1]):
                return
            if abs(pts[k][0]-pts[k+1][0]) < EPS and abs(pts[k][1]-pts[k+1][1]) < EPS:
                return
        L = sum(math.hypot(pts[k+1][0]-pts[k][0], pts[k+1][1]-pts[k][1])
                for k in range(len(pts)-1))
        out.append((len(pts)-1, L, pts))

    if legal_seg(x1, y1, x2, y2):
        add([p, q])

    # L 形（两条正交边，端点必在焊盘中心）
    add([p, (x2, y1), q])
    add([p, (x1, y2), q])

    # 45° + H/V：斜段长度 d = min(adx,ady)，剩余走直线
    d = min(adx, ady)
    if d > EPS:
        sx, sy = math.copysign(d, dx), math.copysign(d, dy)
        add([p, (x1+sx, y1+sy), q])
        add([p, (x2-sx, y2-sy), q])

    # Z 形：中段取两端 x 或 y
    add([p, (x2, y1), (x2, y2), q])
    add([p, (x1, y2), (x2, y2), q])

    out.sort(key=lambda t: (t[0], t[1]))
    seen, uniq = set(), []
    for k, L, pts in out:
        key = tuple((round(a, 4), round(b, 4)) for a, b in pts)
        if key in seen:
            continue
        seen.add(key)
        uniq.append((k, L, pts))
    return uniq


class ExactRouter:
    def __init__(self, model):
        self.m = model
        self.ck = Checker(model)
        self.net_pads = collections.defaultdict(list)
        for c in model['components']:
            for p in c['pads']:
                if p['net']:
                    self.net_pads[p['net']].append(dict(
                        des=c['designator'], pad=p['padNumber'], x=p['x'], y=p['y'],
                        layer=p['layer'], shape=p['shape'], rot=p.get('rotation') or 0,
                        hole=p.get('hole')))
        self.results = {}

    # ---------- 焊盘可用层 ----------
    @staticmethod
    def pad_layers(p):
        return LAYERS[:] if p['layer'] == 12 else [p['layer']]

    # ---------- 过孔合法性 ----------
    def via_ok(self, net, x, y):
        ck = self.ck
        # 板边
        if not (ck.x0 + 12.01 + 11.8 < x < ck.x1 - 12.01 - 11.8 and
                ck.y0 + 12.01 + 11.8 < y < ck.y1 - 12.01 - 11.8):
            return False
        # 与异网焊盘（所有层）
        for p in ck.pads:
            if p['net'] == net:
                continue
            from verify_plan import pt_pad_dist
            if pt_pad_dist(x, y, p) < VIA_R + R_VIA_PAD + 0.3:
                return False
        # 与异网走线（所有层）
        for (tn, ly, ax, ay, bx, by) in ck.tracks:
            if tn == net:
                continue
            from verify_plan import pt_seg_dist
            if pt_seg_dist(x, y, ax, ay, bx, by) < VIA_R + TRACK_W/2 + R_VIA_TRK + 0.3:
                return False
        # 与异网过孔
        for (vn, vx, vy) in ck.vias:
            if vn == net:
                continue
            if math.hypot(x - vx, y - vy) < 2*VIA_R + R_VIA_VIA + 0.3:
                return False
        return True

    def via_candidates(self, net, p, q):
        """在两焊盘附近找合法过孔位置（沿 H/V/45 偏移）。"""
        out = []
        for off in (14, 20, 26, 34, 44, 56, 70, 88, 110, 140, 180, 230):
            for base in (p, q):
                bx, by = base[0], base[1]
                for (ddx, ddy) in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                    for scale in (1, 1.41421356):
                        vx = bx + ddx*off*(scale if (ddx and ddy) else 1)
                        vy = by + ddy*off*(scale if (ddx and ddy) else 1)
                        if self.via_ok(net, vx, vy):
                            out.append((round(vx, 3), round(vy, 3)))
        # 去重
        seen, uniq = set(), []
        for v in out:
            if v in seen:
                continue
            seen.add(v)
            uniq.append(v)
        return uniq

    # ---------- 单网布线 ----------
    def route_net(self, net, pins, budget=8.0):
        """pins: [(x,y,pad_dict)]，pan 顺序由调用方给定。"""
        t0 = time.time()
        segs, vias = [], []
        n = len(pins)
        for i in range(n - 1):
            if time.time() - t0 > budget:
                return None, None, 'budget'
            pa, pb = pins[i], pins[i+1]
            got = self.route_pair(net, pa, pb)
            if got is None:
                return None, None, '%s.%s -> %s.%s' % (
                    pa[2]['des'], pa[2]['pad'], pb[2]['des'], pb[2]['pad'])
            s, v = got
            segs.extend(s)
            vias.extend(v)
        return segs, vias, None

    def route_pair(self, net, pa, pb):
        """两焊盘之间：优先同层直连，其次换层。"""
        ck = self.ck
        la, lb = self.pad_layers(pa[2]), self.pad_layers(pb[2])
        common = [l for l in la if l in lb]
        p, q = (pa[0], pa[1]), (pb[0], pb[1])

        # 同层直接走
        for ly in sorted(common, key=lambda l: (l != 1, l != 2, l)):
            ok = ck.seg_clear(net, ly, p[0], p[1], q[0], q[1], verbose=False) if False else None
            for k, L, pts in cand_paths(p, q):
                if all(ck.seg_clear(net, ly, pts[t][0], pts[t][1],
                                    pts[t+1][0], pts[t+1][1]) for t in range(len(pts)-1)):
                    segs = [((ly), pts[t][0], pts[t][1], pts[t+1][0], pts[t+1][1])
                            for t in range(len(pts)-1)]
                    return segs, []

        # 换层：p -> via -> q（单过孔，落在内层走）
        inner = [l for l in LAYERS if l not in (1, 2)]
        for ly_p in la:
            for ly_q in lb:
                if ly_p == ly_q:
                    continue
                for ly_mid in (ly_p, ly_q) + tuple(inner):
                    va = self.via_candidates(net, p, q)
                    vb = self.via_candidates(net, q, p)
                    for (vax, vay) in va[:60]:
                        if not all(ck.seg_clear(net, ly_p, p[0], p[1], vax, vay, verbose=False)
                                   for _ in [0]) if False else False:
                            pass
                        seg_ok_1 = any(
                            all(ck.seg_clear(net, ly_p, pts[t][0], pts[t][1],
                                             pts[t+1][0], pts[t+1][1])
                                for t in range(len(pts)-1))
                            for k2, L2, pts in cand_paths(p, (vax, vay)))
                        if not seg_ok_1:
                            continue
                        for (vbx, vby) in vb[:60]:
                            seg_ok_2 = any(
                                all(ck.seg_clear(net, ly_q, pts[t][0], pts[t][1],
                                                 pts[t+1][0], pts[t+1][1])
                                    for t in range(len(pts)-1))
                                for k2, L2, pts in cand_paths(q, (vbx, vby)))
                            if not seg_ok_2:
                                continue
                            # 中间段走 ly_mid
                            mid_ok = any(
                                all(ck.seg_clear(net, ly_mid, pts[t][0], pts[t][1],
                                                 pts[t+1][0], pts[t+1][1])
                                    for t in range(len(pts)-1))
                                for k2, L2, pts in cand_paths((vax, vay), (vbx, vby)))
                            if not mid_ok:
                                continue
                            # 组装
                            segs, vias = [], []
                            for k2, L2, pts in cand_paths(p, (vax, vay)):
                                if all(ck.seg_clear(net, ly_p, pts[t][0], pts[t][1],
                                                    pts[t+1][0], pts[t+1][1])
                                       for t in range(len(pts)-1)):
                                    segs += [(ly_p, pts[t][0], pts[t][1], pts[t+1][0], pts[t+1][1])
                                             for t in range(len(pts)-1)]
                                    break
                            segs_mid = None
                            for k2, L2, pts in cand_paths((vax, vay), (vbx, vby)):
                                if all(ck.seg_clear(net, ly_mid, pts[t][0], pts[t][1],
                                                    pts[t+1][0], pts[t+1][1])
                                       for t in range(len(pts)-1)):
                                    segs_mid = pts
                                    break
                            if segs_mid is None:
                                continue
                            segs += [(ly_mid, segs_mid[t][0], segs_mid[t][1],
                                      segs_mid[t+1][0], segs_mid[t+1][1])
                                     for t in range(len(segs_mid)-1)]
                            for k2, L2, pts in cand_paths((vbx, vby), q):
                                if all(ck.seg_clear(net, ly_q, pts[t][0], pts[t][1],
                                                    pts[t+1][0], pts[t+1][1])
                                       for t in range(len(pts)-1)):
                                    segs += [(ly_q, pts[t][0], pts[t][1], pts[t+1][0], pts[t+1][1])
                                             for t in range(len(pts)-1)]
                                    break
                            vias = [(vax, vay), (vbx, vby)]
                            return segs, vias
        return None

    def commit(self, net, segs, vias):
        for (ly, x1, y1, x2, y2) in segs:
            self.ck.add_track(net, ly, x1, y1, x2, y2)
        for (x, y) in vias:
            self.ck.add_via(net, x, y)
