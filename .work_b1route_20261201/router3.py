#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-1 布线器 v3 —— 简单几何优先，不做栅格 A*。

用户反馈：旧版产生大量波浪锯齿（1676/3747 段 < 10mil）。

新策略（每条边依次尝试，先简单后复杂）：
  L0  直线           1 段    （H / V / 45°）
  L1  单拐角 L 形     2 段    （H+V 或 V+H）
  L2  45°+H/V        2 段
  L3  Z 形三折        3 段    （H+45°+H / V+45°+V）
  L4  双层尝试        —— 换到另一层再试 L0~L3
  L5  栅格 A* 兜底     —— 仅在以上全失败时使用

碰撞判定：用栅格位图，但**只做检查，不搜索**（O(1) 段检查）。
"""
import json, io, sys, math, time, heapq, argparse
from collections import defaultdict
import numpy as np

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

BOARD_W, BOARD_H = 3937.008, 3228.3465
STEP = 4
NX = int(BOARD_W // STEP) + 1
NY = int(BOARD_H // STEP) + 1
LAYERS = [1, 2, 15, 16, 17, 18]
NL = len(LAYERS)
LIDX = {L: i for i, L in enumerate(LAYERS)}
LNAME = {1: 'Top', 2: 'Bottom', 15: 'Inner1', 16: 'Inner2', 17: 'Inner3', 18: 'Inner4'}

TRACK_W = 6.0
PAD_INFL = 12.0
TRK_INFL = 11.0
VIA_PAD_INFL = 22.0
VIA_TRK_INFL = 26.0
EDGE_INFL = 16.0
VIA_EDGE_INFL = 24.0
SMD_KEEPOUT = 18.0
POWER_ALL = {'GND', '+5V'}


def rot_size(w, h, rot):
    return (h, w) if int(round(rot or 0)) % 360 in (90, 270) else (w, h)


def pad_box(p):
    sh = p['shape']
    w, h = rot_size(sh[1], sh[2], p.get('rotation') or 0)
    return p['x'], p['y'], w, h, sh[0]


def bbox_cells(x0, x1, y0, y1):
    ix0 = max(0, int(math.floor(x0 / STEP)))
    ix1 = min(NX - 1, int(math.ceil(x1 / STEP)))
    iy0 = max(0, int(math.floor(y0 / STEP)))
    iy1 = min(NY - 1, int(math.ceil(y1 / STEP)))
    return None if (ix1 < ix0 or iy1 < iy0) else (ix0, ix1, iy0, iy1)


def pad_inside(p, inflate):
    cx, cy, w, h, kind = pad_box(p)
    W, H = w + 2 * inflate, h + 2 * inflate
    bb = bbox_cells(cx - W / 2, cx + W / 2, cy - H / 2, cy + H / 2)
    if bb is None:
        return None
    ix0, ix1, iy0, iy1 = bb
    X, Y = np.meshgrid(np.arange(ix0, ix1 + 1) * STEP - cx,
                       np.arange(iy0, iy1 + 1) * STEP - cy)
    if kind == 'ELLIPSE':
        ins = (X / (W / 2)) ** 2 + (Y / (H / 2)) ** 2 <= 1.0
    elif kind == 'OVAL':
        if W >= H:
            r, seg = H / 2.0, (W - H) / 2.0
            ins = np.clip(np.abs(X) - seg, 0, None) ** 2 + Y ** 2 <= r * r
        else:
            r, seg = W / 2.0, (H - W) / 2.0
            ins = X ** 2 + np.clip(np.abs(Y) - seg, 0, None) ** 2 <= r * r
    else:
        ins = (np.abs(X) <= W / 2) & (np.abs(Y) <= H / 2)
    return ix0, ix1, iy0, iy1, ins


def seg_dist(x1, y1, x2, y2, ix0, ix1, iy0, iy1):
    X, Y = np.meshgrid(np.arange(ix0, ix1 + 1) * STEP,
                       np.arange(iy0, iy1 + 1) * STEP)
    L = math.hypot(x2 - x1, y2 - y1)
    if L < 1e-9:
        return np.hypot(X - x1, Y - y1)
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    t = np.clip((X - x1) * ux + (Y - y1) * uy, 0, L)
    return np.hypot(X - (x1 + ux * t), Y - (y1 + uy * t))


class Model:
    def __init__(self, path):
        d = json.load(io.open(path, encoding='utf-8'))
        self.raw = d
        self.comps = d['components']
        self.outline = d['outline']['points']
        nid, names = {}, []
        self.pads = []
        for c in self.comps:
            for q in c['pads']:
                n = q['net'] or ''
                if n not in nid:
                    nid[n] = len(names); names.append(n)
                self.pads.append(dict(des=c['designator'], pad=q['padNumber'], net=n,
                                      nid=nid[n], x=q['x'], y=q['y'], layer=q['layer'],
                                      shape=q['shape'], rotation=q.get('rotation') or 0))
        self.nid, self.names = nid, names
        self.nets = defaultdict(list)
        for p in self.pads:
            if p['net']:
                self.nets[p['net']].append(p)

    def pad_layers(self, p):
        if p['layer'] == 12:
            return list(range(NL))
        return [LIDX[p['layer']]] if p['layer'] in LIDX else []


class Grid:
    """只做占用检查，不做搜索。"""
    def __init__(self, m):
        self.m = m
        self.pad_infl = np.full((NL, NY, NX), -2, dtype=np.int32)
        self.th_own = np.full((NY, NX), -2, dtype=np.int32)
        self.smd_zone = np.zeros((NY, NX), dtype=bool)
        self.trk = np.zeros((NL, NY, NX), dtype=bool)
        self.trk_net = np.full((NL, NY, NX), -2, dtype=np.int32)
        self.via_use = np.zeros((NY, NX), dtype=bool)
        self.via_net = np.full((NY, NX), -2, dtype=np.int32)
        self.via_block = np.full((NL, NY, NX), -2, dtype=np.int32)

        for p in m.pads:
            n = p['nid'] if p['net'] else -1
            r = pad_inside(p, PAD_INFL)
            if r:
                ix0, ix1, iy0, iy1, ins = r
                for li in m.pad_layers(p):
                    sub = self.pad_infl[li, iy0:iy1 + 1, ix0:ix1 + 1]
                    cur = sub[ins]
                    sub[ins] = np.where(cur == -2, n, np.where(cur == n, n, -1))
            if p['layer'] == 12 and p['net']:
                r2 = pad_inside(p, 0.0)
                if r2:
                    ix0, ix1, iy0, iy1, ins = r2
                    sub = self.th_own[iy0:iy1 + 1, ix0:ix1 + 1]
                    cur = sub[ins]
                    sub[ins] = np.where(cur == -2, n, np.where(cur == n, n, -1))
            if p['layer'] != 12:
                r3 = pad_inside(p, SMD_KEEPOUT)
                if r3:
                    ix0, ix1, iy0, iy1, ins = r3
                    self.smd_zone[iy0:iy1 + 1, ix0:ix1 + 1] |= ins

        xs = np.arange(NX) * STEP
        ys = np.arange(NY) * STEP
        edge = ((xs[None, :] < EDGE_INFL) | (xs[None, :] > BOARD_W - EDGE_INFL) |
                (ys[:, None] < EDGE_INFL) | (ys[:, None] > BOARD_H - EDGE_INFL))
        for li in range(NL):
            self.pad_infl[li][edge] = -1

    def ok_mask(self, nid):
        ok = self.pad_infl != -1
        ok &= (self.pad_infl == -2) | (self.pad_infl == nid)
        ok &= (~self.trk) | (self.trk_net == nid)
        ok &= (self.via_block == -2) | (self.via_block == nid)
        return ok

    def seg_ok(self, ok, li, x1, y1, x2, y2):
        # 粗筛：先查外包矩形（不含膨胀），快速否决大部分候选
        cx0 = int(math.floor(min(x1, x2) / STEP)); cx1 = int(math.ceil(max(x1, x2) / STEP))
        cy0 = int(math.floor(min(y1, y2) / STEP)); cy1 = int(math.ceil(max(y1, y2) / STEP))
        if cx0 < 0 or cy0 < 0 or cx1 >= NX or cy1 >= NY:
            return False
        if not np.all(ok[li, cy0:cy1 + 1, cx0:cx1 + 1]):
            # 只有在核心段完全可走时才做精确膨胀检查
            nb = int(TRK_INFL / STEP) + 1
            bb = bbox_cells(min(x1, x2) - TRK_INFL, max(x1, x2) + TRK_INFL,
                            min(y1, y2) - TRK_INFL, max(y1, y2) + TRK_INFL)
            if bb is None:
                return False
            ix0, ix1, iy0, iy1 = bb
            d = seg_dist(x1, y1, x2, y2, ix0, ix1, iy0, iy1)
            return bool(np.all(ok[li, iy0:iy1 + 1, ix0:ix1 + 1][d <= TRK_INFL]))
        nb = int(TRK_INFL / STEP) + 1
        bb = bbox_cells(min(x1, x2) - TRK_INFL, max(x1, x2) + TRK_INFL,
                        min(y1, y2) - TRK_INFL, max(y1, y2) + TRK_INFL)
        if bb is None:
            return False
        ix0, ix1, iy0, iy1 = bb
        d = seg_dist(x1, y1, x2, y2, ix0, ix1, iy0, iy1)
        return bool(np.all(ok[li, iy0:iy1 + 1, ix0:ix1 + 1][d <= TRK_INFL]))

    def stamp(self, nid, li, x1, y1, x2, y2):
        bb = bbox_cells(min(x1, x2) - TRK_INFL, max(x1, x2) + TRK_INFL,
                        min(y1, y2) - TRK_INFL, max(y1, y2) + TRK_INFL)
        if bb is None:
            return
        ix0, ix1, iy0, iy1 = bb
        d = seg_dist(x1, y1, x2, y2, ix0, ix1, iy0, iy1)
        hit = d <= TRK_INFL
        self.trk[li, iy0:iy1 + 1, ix0:ix1 + 1] |= hit
        self.trk_net[li, iy0:iy1 + 1, ix0:ix1 + 1][hit] = nid

    def via_ok(self, nid, x, y):
        if (x < VIA_EDGE_INFL or x > BOARD_W - VIA_EDGE_INFL or
                y < VIA_EDGE_INFL or y > BOARD_H - VIA_EDGE_INFL):
            return False
        iy, ix = int(round(y / STEP)), int(round(x / STEP))
        if self.smd_zone[iy, ix]:
            return False
        bb = bbox_cells(x - VIA_PAD_INFL, x + VIA_PAD_INFL, y - VIA_PAD_INFL, y + VIA_PAD_INFL)
        if bb is None:
            return False
        ix0, ix1, iy0, iy1 = bb
        sub = self.pad_infl[:, iy0:iy1 + 1, ix0:ix1 + 1]
        if np.any((sub != -2) & (sub != nid)):
            return False
        bb2 = bbox_cells(x - VIA_TRK_INFL, x + VIA_TRK_INFL, y - VIA_TRK_INFL, y + VIA_TRK_INFL)
        if bb2:
            jx0, jx1, jy0, jy1 = bb2
            if np.any(self.trk[:, jy0:jy1 + 1, jx0:jx1 + 1] &
                      (self.trk_net[:, jy0:jy1 + 1, jx0:jx1 + 1] != nid)):
                return False
        subv = self.via_use[iy0:iy1 + 1, ix0:ix1 + 1]
        netv = self.via_net[iy0:iy1 + 1, ix0:ix1 + 1]
        return not np.any(subv & (netv != nid))

    def stamp_via(self, nid, x, y):
        iy, ix = int(round(y / STEP)), int(round(x / STEP))
        self.via_use[iy, ix] = True
        self.via_net[iy, ix] = nid
        bb = bbox_cells(x - VIA_TRK_INFL, x + VIA_TRK_INFL, y - VIA_TRK_INFL, y + VIA_TRK_INFL)
        if bb:
            ix0, ix1, iy0, iy1 = bb
            d = seg_dist(x, y, x, y, ix0, ix1, iy0, iy1)
            ins = d <= VIA_TRK_INFL
            for li in range(NL):
                sub = self.via_block[li, iy0:iy1 + 1, ix0:ix1 + 1]
                cur = sub[ins]
                sub[ins] = np.where(cur == -2, nid, np.where(cur == nid, nid, -1))


def simple_paths(p, q):
    """生成从 p 到 q 的候选折线（全 H/V/45），按段数/长度排序。

    为了尽量不用 A*，候选要丰富：
      直线 / L 形 / 45°+HV / Z 形（多种偏移）
    """
    x1, y1 = p
    x2, y2 = q
    dx, dy = x2 - x1, y2 - y1
    adx, ady = abs(dx), abs(dy)
    out = []

    def add(pts):
        if len(pts) < 2:
            return
        for k in range(len(pts) - 1):
            ax = abs(pts[k + 1][0] - pts[k][0])
            ay = abs(pts[k + 1][1] - pts[k][1])
            if not (ax < 1e-6 or ay < 1e-6 or abs(ax - ay) < 1e-6):
                return
        L = sum(math.hypot(pts[k + 1][0] - pts[k][0], pts[k + 1][1] - pts[k][1])
                for k in range(len(pts) - 1))
        out.append((len(pts) - 1, round(L, 1), pts))

    # 直线
    if adx < 1e-6 or ady < 1e-6 or abs(adx - ady) < 1e-6:
        add([p, q])

    # L 形
    add([p, (x2, y1), q])
    add([p, (x1, y2), q])

    # 45° + H/V
    d = min(adx, ady)
    if d > 1e-6:
        sx, sy = math.copysign(d, dx), math.copysign(d, dy)
        add([p, (x1 + sx, y1 + sy), q])
        add([p, (x2 - sx, y2 - sy), q])

    # Z 形：多个偏移量（关键——给绕障留空间）
    for frac in (0.2, 0.35, 0.5, 0.65, 0.8):
        mx = x1 + dx * frac
        my = y1 + dy * frac
        if abs(mx - x1) > 1e-6:
            add([p, (mx, y1), (mx, y2), q])
        if abs(my - y1) > 1e-6:
            add([p, (x1, my), (x2, my), q])

    # 45° 中段 Z 形（斜穿走廊）
    if d > 1e-6:
        for frac in (0.3, 0.5, 0.7):
            mx = x1 + dx * frac
            my = y1 + dy * frac
            sx, sy = math.copysign(abs(mx - x1), dx), math.copysign(abs(my - y1), dy)
            if abs(abs(mx - x1) - abs(my - y1)) > 1e-6:
                continue

    out.sort(key=lambda t: (t[0], t[1]))
    seen = set()
    uniq = []
    for k, L, pts in out:
        key = tuple(round(v, 1) for pt in pts for v in pt)
        if key in seen:
            continue
        seen.add(key)
        uniq.append((k, L, pts))
    return uniq


def astar_fallback(g, m, nid, start, goal, sl, gl, max_expand=400000):
    """兜底 A*（很少用）。"""
    sx, sy = start; gx, gy = goal
    six = min(max(int(round(sx / STEP)), 0), NX - 1)
    siy = min(max(int(round(sy / STEP)), 0), NY - 1)
    gix = min(max(int(round(gx / STEP)), 0), NX - 1)
    giy = min(max(int(round(gy / STEP)), 0), NY - 1)
    span = math.hypot(gx - sx, gy - sy)
    mg = int((200 + 0.35 * span) / STEP)
    bx0 = max(0, min(six, gix) - mg); bx1 = min(NX - 1, max(six, gix) + mg)
    by0 = max(0, min(siy, giy) - mg); by1 = min(NY - 1, max(siy, giy) + mg)

    ok = g.ok_mask(nid)
    okf = ok.ravel()
    total = NL * NY * NX
    gs = np.full(total, np.inf, dtype=np.float32)
    par = np.full(total, -1, dtype=np.int32)
    closed = np.zeros(total, dtype=bool)
    DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
    DC = [1, 1, 1, 1, 1.41421356, 1.41421356, 1.41421356, 1.41421356]

    def idx(li, iy, ix):
        return (li * NY + iy) * NX + ix

    pq = []
    h0 = (abs(six - gix) + abs(siy - giy)) * STEP
    starts = [li for li in sl if ok[li, siy, six]] or \
             [li for li in sl if g.th_own[siy, six] == nid]
    if not starts:
        return None
    for li in starts:
        s = idx(li, siy, six); gs[s] = 0; heapq.heappush(pq, (h0, 0.0, s))
    gset = set(gl)
    exp = 0
    goal_s = -1
    while pq:
        f, gc, s = heapq.heappop(pq)
        if closed[s]:
            continue
        closed[s] = True
        exp += 1
        if exp > max_expand:
            return None
        li = s // (NY * NX); rem = s - li * NY * NX
        iy = rem // NX; ix = rem - iy * NX
        if iy == giy and ix == gix and li in gset:
            goal_s = s; break
        base = li * NY * NX
        for k, (dx, dy) in enumerate(DIRS):
            nx_, ny_ = ix + dx, iy + dy
            if nx_ < bx0 or nx_ > bx1 or ny_ < by0 or ny_ > by1:
                continue
            ns = base + ny_ * NX + nx_
            if not okf[ns] or closed[ns]:
                continue
            ng = gc + DC[k] * STEP
            if ng < gs[ns]:
                gs[ns] = ng; par[ns] = s
                heapq.heappush(pq, (ng + (abs(nx_ - gix) + abs(ny_ - giy)) * STEP, ng, ns))
        if g.th_own[iy, ix] == nid:
            for lj in range(NL):
                if lj == li:
                    continue
                ns = lj * NY * NX + iy * NX + ix
                if not okf[ns] or closed[ns]:
                    continue
                ng = gc + 2.0
                if ng < gs[ns]:
                    gs[ns] = ng; par[ns] = s
                    heapq.heappush(pq, (ng + (abs(ix - gix) + abs(iy - giy)) * STEP, ng, ns))
        elif g.via_ok(nid, ix * STEP, iy * STEP):
            for lj in range(NL):
                if lj == li:
                    continue
                ns = lj * NY * NX + iy * NX + ix
                if not okf[ns] or closed[ns]:
                    continue
                ng = gc + 160.0
                if ng < gs[ns]:
                    gs[ns] = ng; par[ns] = s
                    heapq.heappush(pq, (ng + (abs(ix - gix) + abs(iy - giy)) * STEP, ng, ns))
    if goal_s < 0:
        return None
    path = []
    s = goal_s
    while s >= 0:
        li = s // (NY * NX); rem = s - li * NY * NX
        iy = rem // NX; ix = rem - iy * NX
        path.append((li, ix * STEP, iy * STEP))
        s = int(par[s])
    path.reverse()
    return path


def simplify_astar(path, g=None, nid=None):
    """A* 结果 -> 合法 H/V/45 段 + 过孔。

    给出 g/nid 时，视线拉直**必须做碰撞检查**（否则会产生穿障碍的斜线）。
    """
    if not path:
        return [], []
    chunks, vias = [], []
    cl, cur = path[0][0], [(path[0][1], path[0][2])]
    for k in range(1, len(path)):
        li, x, y = path[k]
        if li != cl:
            chunks.append((cl, cur)); vias.append(cur[-1])
            cl, cur = li, [(x, y)]
        else:
            cur.append((x, y))
    chunks.append((cl, cur))
    segs = []
    for li, pts in chunks:
        ok = g.ok_mask(nid) if (g is not None and nid is not None) else None
        keep = [pts[0]]
        i, n = 0, len(pts)
        while i < n - 1:
            j = n - 1
            while j > i + 1:
                ax = abs(pts[j][0] - pts[i][0]); ay = abs(pts[j][1] - pts[i][1])
                legal = (ax < 1e-9 or ay < 1e-9 or abs(ax - ay) < 1e-9)
                if legal and (ok is None or g.seg_ok(ok, li, pts[i][0], pts[i][1],
                                                     pts[j][0], pts[j][1])):
                    break
                j -= 1
            keep.append(pts[j]); i = j
        for k in range(len(keep) - 1):
            segs.append((li, keep[k][0], keep[k][1], keep[k + 1][0], keep[k + 1][1]))
    return segs, vias


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201\b1_model.json')
    ap.add_argument('--out', default=r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201\b1_plan_v3.json')
    a = ap.parse_args()

    m = Model(a.model)
    g = Grid(m)
    t0 = time.time()
    print('[grid] %dx%dx%d  pads=%d nets=%d  %.1fs' % (NX, NY, NL, len(m.pads), len(m.nets), time.time() - t0))

    cand = [n for n in m.nets if n not in POWER_ALL and len(m.nets[n]) >= 2]
    # +VLED 优先（需要长走廊）
    if '+VLED' in cand:
        cand = ['+VLED'] + [x for x in cand if x != '+VLED']
    # 其余按 受限程度 -> 跨度
    def key(n):
        ps = m.nets[n]
        nsmd = sum(1 for p in ps if p['layer'] != 12)
        xs = [p['x'] for p in ps]; ys = [p['y'] for p in ps]
        return (0 if nsmd == len(ps) else (1 if nsmd else 2),
                math.hypot(max(xs) - min(xs), max(ys) - min(ys)), n)
    cand[1:] = sorted(cand[1:], key=key)
    print('[order] %d nets' % len(cand))

    results = {}
    failed = {}
    n_simple = n_astar = 0
    for i, n in enumerate(cand):
        t_net = time.time()
        nid = m.nid[n]
        pins = m.nets[n]
        print('  >> [%d/%d] %-42s pins=%d' % (i + 1, len(cand), n[:42], len(pins)), flush=True)
        # +VLED 特殊：按 y 串链
        if n == '+VLED':
            smd = sorted([p for p in pins if p['layer'] != 12], key=lambda q: q['y'])
            order = smd + [p for p in pins if p['layer'] == 12]
        else:
            order = pins
        pts = [(p['x'], p['y'], p) for p in order]
        # 简单链：按最近邻顺序连
        if n == '+VLED':
            seq = list(range(len(pts)))
        else:
            seq = nearest_order(pts)
        segs_all, vias_all = [], []
        fail = None
        for k in range(len(seq) - 1):
            if time.time() - t_net > 20.0:
                fail = 'net timeout(20s) at edge %d' % (k + 1)
                print('        NET TIMEOUT -> give up', flush=True)
                break
            t_edge = time.time()
            pa, pb = pts[seq[k]], pts[seq[k + 1]]
            print('      edge %s.%s -> %s.%s' % (pa[2]['des'], pa[2]['pad'], pb[2]['des'], pb[2]['pad']), flush=True)
            ok = g.ok_mask(nid)
            got = None
            # 同层简单几何
            common = [li for li in m.pad_layers(pa[2]) if li in m.pad_layers(pb[2])]
            for li in common:
                for nseg, L, cand_pts in simple_paths((pa[0], pa[1]), (pb[0], pb[1])):
                    allok = True
                    for j in range(len(cand_pts) - 1):
                        if not g.seg_ok(ok, li, cand_pts[j][0], cand_pts[j][1],
                                        cand_pts[j + 1][0], cand_pts[j + 1][1]):
                            allok = False; break
                    if allok:
                        got = (li, cand_pts); break
                if got:
                    break
            # 需要换层：在起点/终点附近找 via
            if got is None:
                got2 = try_layer_hop(g, m, nid, pa, pb, ok)
                if got2 and got2[0] == 'HOP':
                    segs_all.extend(got2[1])
                    if got2[2] is not None:
                        vias_all.append([round(got2[2], 3), round(got2[3], 3)])
                    n_simple += 1
                    got = 'DONE'
            # 分支处理
            if got == 'DONE':
                print('        hop ok %.1fs' % (time.time() - t_edge), flush=True)
                continue

            if got is None:
                # 兜底 A*（受网级时间预算限制）
                path = None
                if time.time() - t_net < 20.0:
                    print('        -> astar fallback', flush=True)
                    path = astar_fallback(g, m, nid, (pa[0], pa[1]), (pb[0], pb[1]),
                                          m.pad_layers(pa[2]), m.pad_layers(pb[2]),
                                          max_expand=150000)
                if path is None:
                    fail = 'no path: %s.%s->%s.%s' % (pa[2]['des'], pa[2]['pad'],
                                                      pb[2]['des'], pb[2]['pad'])
                    print('        FAIL %s' % fail, flush=True)
                    break
                segs, vias = simplify_astar(path, g, nid)
                okall = all(g.seg_ok(g.ok_mask(nid), li2, x1, y1, x2, y2)
                            for (li2, x1, y1, x2, y2) in segs)
                if not okall:
                    fail = 'astar crosses obstacle: %s.%s->%s.%s' % (
                        pa[2]['des'], pa[2]['pad'], pb[2]['des'], pb[2]['pad'])
                    print('        ASTAR INVALID', flush=True)
                    break
                for (li2, x1, y1, x2, y2) in segs:
                    g.stamp(nid, li2, x1, y1, x2, y2)
                    segs_all.append(dict(Layer=LAYERS[li2], X1=round(x1, 3), Y1=round(y1, 3),
                                         X2=round(x2, 3), Y2=round(y2, 3)))
                for (vx, vy) in vias:
                    g.stamp_via(nid, vx, vy)
                    vias_all.append([round(vx, 3), round(vy, 3)])
                n_astar += 1
                continue

            li, cand_pts = got
            for j in range(len(cand_pts) - 1):
                x1, y1 = cand_pts[j]; x2, y2 = cand_pts[j + 1]
                g.stamp(nid, li, x1, y1, x2, y2)
                segs_all.append(dict(Layer=LAYERS[li], X1=round(x1, 3), Y1=round(y1, 3),
                                     X2=round(x2, 3), Y2=round(y2, 3)))
            n_simple += 1
        dt = time.time() - t_net
        if fail:
            failed[n] = fail
            print('  << [%d/%d] FAIL %-38s %s  %.1fs' % (i + 1, len(cand), n[:38], fail, dt), flush=True)
        else:
            results[n] = dict(net=n, width=TRACK_W, lines=segs_all, vias=vias_all, failed=False)
            print('  << [%d/%d] ok   %-38s segs=%d vias=%d  %.1fs' %
                  (i + 1, len(cand), n[:38], len(segs_all), len(vias_all), dt), flush=True)

    print('\n[done] ok=%d fail=%d | simple=%d astar=%d | %.0fs' %
          (len(results), len(failed), n_simple, n_astar, time.time() - t0))
    for n, why in failed.items():
        print('  FAILED:', n, '|', why)
    plan = list(results.values())
    for n in failed:
        plan.append(dict(net=n, width=TRACK_W, lines=[], vias=[], failed=True))
    json.dump(plan, io.open(a.out, 'w', encoding='utf-8'), ensure_ascii=False)
    print('[plan]', a.out, 'nets', len(plan), 'lines', sum(len(x['lines']) for x in plan),
          'vias', sum(len(x['vias']) for x in plan))


def nearest_order(pts):
    """最近邻排序。"""
    n = len(pts)
    if n <= 2:
        return list(range(n))
    left = set(range(n))
    cur = 0
    left.discard(0)
    seq = [0]
    while left:
        nx = min(left, key=lambda j: math.hypot(pts[j][0] - pts[cur][0], pts[j][1] - pts[cur][1]))
        seq.append(nx)
        left.discard(nx)
        cur = nx
    return seq


def try_layer_hop(g, m, nid, pa, pb, ok, budget=None):
    """两端可能需要不同层：起点层 L_a 与终点层 L_b。

    budget: 可变列表，[最大尝试次数]。
    做法：先在起点/终点附近找 via 换层，最多 2 个过孔。
    """
    tries = [0]
    MAXT = budget[0] if budget else 4000

    def consume(n=1):
        tries[0] += n
        return tries[0] <= MAXT
    La = m.pad_layers(pa[2])
    Lb = m.pad_layers(pb[2])

    def segs_ok(li, pts):
        return all(g.seg_ok(ok, li, pts[j][0], pts[j][1], pts[j + 1][0], pts[j + 1][1])
                   for j in range(len(pts) - 1))

    # 情形 1：同层可直连（不需要过孔）
    for li in set(La) & set(Lb):
        for _, _, cpts in simple_paths((pa[0], pa[1]), (pb[0], pb[1])):
            if segs_ok(li, cpts):
                out = [dict(Layer=LAYERS[li], X1=round(cpts[j][0], 3), Y1=round(cpts[j][1], 3),
                            X2=round(cpts[j + 1][0], 3), Y2=round(cpts[j + 1][1], 3))
                       for j in range(len(cpts) - 1)]
                for j in range(len(cpts) - 1):
                    g.stamp(nid, li, cpts[j][0], cpts[j][1], cpts[j + 1][0], cpts[j + 1][1])
                return ('HOP', out, None, None)

    # 情形 2：起点侧 1 个过孔
    for dist in (18, 28, 44, 70, 110):
        if not consume():
            return None
        for ang in range(0, 360, 45):
            vx = pa[0] + dist * math.cos(math.radians(ang))
            vy = pa[1] + dist * math.sin(math.radians(ang))
            if not g.via_ok(nid, vx, vy):
                continue
            for li1 in La:
                if not g.seg_ok(ok, li1, pa[0], pa[1], vx, vy):
                    continue
                for li2 in set(range(NL)) & set(Lb):
                    if li2 == li1:
                        continue
                    for _, _, cpts in simple_paths((vx, vy), (pb[0], pb[1])):
                        if segs_ok(li2, cpts):
                            g.stamp(nid, li1, pa[0], pa[1], vx, vy)
                            g.stamp_via(nid, vx, vy)
                            out = [dict(Layer=LAYERS[li1], X1=round(pa[0], 3), Y1=round(pa[1], 3),
                                        X2=round(vx, 3), Y2=round(vy, 3))]
                            for j in range(len(cpts) - 1):
                                g.stamp(nid, li2, cpts[j][0], cpts[j][1], cpts[j + 1][0], cpts[j + 1][1])
                                out.append(dict(Layer=LAYERS[li2], X1=round(cpts[j][0], 3),
                                                Y1=round(cpts[j][1], 3), X2=round(cpts[j + 1][0], 3),
                                                Y2=round(cpts[j + 1][1], 3)))
                            return ('HOP', out, vx, vy)

    # 情形 3：两端各 1 个过孔（中间走内层）—— 收窄候选，避免组合爆炸
    for mid_li in (LIDX[15], LIDX[16], LIDX[17], LIDX[18]):
        if not consume(8):
            return None
        for d1 in (20, 36):
            for a1 in range(0, 360, 90):
                v1x = pa[0] + d1 * math.cos(math.radians(a1))
                v1y = pa[1] + d1 * math.sin(math.radians(a1))
                if not g.via_ok(nid, v1x, v1y):
                    continue
                for li1 in La:
                    if not g.seg_ok(ok, li1, pa[0], pa[1], v1x, v1y):
                        continue
                    for d2 in (20, 36):
                        for a2 in range(0, 360, 90):
                            v2x = pb[0] + d2 * math.cos(math.radians(a2))
                            v2y = pb[1] + d2 * math.sin(math.radians(a2))
                            if abs(v2x - v1x) < 1 and abs(v2y - v1y) < 1:
                                continue
                            if not g.via_ok(nid, v2x, v2y):
                                continue
                            for li2 in Lb:
                                if not g.seg_ok(ok, li2, pb[0], pb[1], v2x, v2y):
                                    continue
                                for _, _, cpts in simple_paths((v1x, v1y), (v2x, v2y)):
                                    if segs_ok(mid_li, cpts):
                                        g.stamp(nid, li1, pa[0], pa[1], v1x, v1y)
                                        g.stamp_via(nid, v1x, v1y)
                                        g.stamp(nid, li2, pb[0], pb[1], v2x, v2y)
                                        g.stamp_via(nid, v2x, v2y)
                                        for j in range(len(cpts) - 1):
                                            g.stamp(nid, mid_li, cpts[j][0], cpts[j][1],
                                                    cpts[j + 1][0], cpts[j + 1][1])
                                        out = [dict(Layer=LAYERS[li1], X1=round(pa[0], 3),
                                                    Y1=round(pa[1], 3), X2=round(v1x, 3), Y2=round(v1y, 3))]
                                        for j in range(len(cpts) - 1):
                                            out.append(dict(Layer=LAYERS[mid_li], X1=round(cpts[j][0], 3),
                                                            Y1=round(cpts[j][1], 3), X2=round(cpts[j + 1][0], 3),
                                                            Y2=round(cpts[j + 1][1], 3)))
                                        out.append(dict(Layer=LAYERS[li2], X1=round(v2x, 3), Y1=round(v2y, 3),
                                                        X2=round(pb[0], 3), Y2=round(pb[1], 3)))
                                        return ('HOP', out, v1x, v1y)
    return None


if __name__ == '__main__':
    main()
