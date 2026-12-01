#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-1 六层布线器 v2 —— 定长数组 A* + 有界搜索框。

几何约定（现场 dump 实测，不套表）：
  * pad.layer == 12 -> 通孔(TH)，物理贯通 6 层，可在其铜区换层，零过孔
  * pad.layer == 2  -> SMD，只在 Bottom 层
  * pad.shape = ['ELLIPSE',w,h] / ['OVAL',w,h] / ['RECT',w,h,r]
    w/h 是**未旋转**尺寸，按 pad.rotation 旋转

真实 DRC 规则（pcb dump rules.spacingMil 实测）：
  Track-Track 4.02 | Track-Pad 5.98 | Track-Hole 6.93 | Track-Outline 11.8
  Via-Pad 5.98 | Via-Via 5.98 | Via-Track 5.98 | Via-Outline 11.8
  via 外径 24.02  track 默认 10 / 最小 5

障碍膨胀（保守向上取整）：
  pad  -> 12 mil  (需 5.98 + 3.0 = 8.98)
  track-> 11 mil  (需 4.02 + 6.0 = 10.02)
  via  -> pad 18 mil (需 5.98+12.01=17.99) / track 21 mil (需 20.99)
  edge -> 16 mil  (需 11.8 + 3.0 = 14.8)
"""
import json, io, sys, math, heapq, time, argparse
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
BODY_INFL = 8.0

POWER = {'GND', '+5V'}   # GND/+5V 靠铺铜；+VLED 走实体主干
GND_FIRST = False
TOTAL = NL * NY * NX


def rot_size(w, h, rot):
    r = int(round(rot or 0)) % 360
    return (h, w) if r in (90, 270) else (w, h)


def pad_box(p):
    sh = p['shape']
    kind = sh[0]
    w, h = sh[1], sh[2]
    w, h = rot_size(w, h, p.get('rotation') or 0)
    return p['x'], p['y'], w, h, kind


def _bbox_cells(x0, x1, y0, y1):
    ix0 = max(0, int(math.floor(x0 / STEP)))
    ix1 = min(NX - 1, int(math.ceil(x1 / STEP)))
    iy0 = max(0, int(math.floor(y0 / STEP)))
    iy1 = min(NY - 1, int(math.ceil(y1 / STEP)))
    if ix1 < ix0 or iy1 < iy0:
        return None
    return ix0, ix1, iy0, iy1


def stamp_pad(mask, li, p, inflate):
    cx, cy, w, h, kind = pad_box(p)
    W, H = w + 2 * inflate, h + 2 * inflate
    bb = _bbox_cells(cx - W / 2, cx + W / 2, cy - H / 2, cy + H / 2)
    if bb is None:
        return
    ix0, ix1, iy0, iy1 = bb
    X, Y = np.meshgrid(np.arange(ix0, ix1 + 1) * STEP - cx,
                       np.arange(iy0, iy1 + 1) * STEP - cy)
    if kind == 'ELLIPSE':
        inside = (X / (W / 2)) ** 2 + (Y / (H / 2)) ** 2 <= 1.0
    elif kind == 'OVAL':
        if W >= H:
            r, seg = H / 2.0, (W - H) / 2.0
            dx = np.clip(np.abs(X) - seg, 0, None)
            inside = dx ** 2 + Y ** 2 <= r * r
        else:
            r, seg = W / 2.0, (H - W) / 2.0
            dy = np.clip(np.abs(Y) - seg, 0, None)
            inside = X ** 2 + dy ** 2 <= r * r
    else:
        inside = (np.abs(X) <= W / 2) & (np.abs(Y) <= H / 2)
    mask[li, iy0:iy1 + 1, ix0:ix1 + 1] |= inside


def stamp_rect(mask, li, x0, y0, x1, y1, inflate):
    bb = _bbox_cells(x0 - inflate, x1 + inflate, y0 - inflate, y1 + inflate)
    if bb is None:
        return
    ix0, ix1, iy0, iy1 = bb
    X, Y = np.meshgrid(np.arange(ix0, ix1 + 1) * STEP,
                       np.arange(iy0, iy1 + 1) * STEP)
    inside = ((X >= x0 - inflate) & (X <= x1 + inflate) &
              (Y >= y0 - inflate) & (Y <= y1 + inflate))
    mask[li, iy0:iy1 + 1, ix0:ix1 + 1] |= inside


def seg_dist_grid(x1, y1, x2, y2, ix0, ix1, iy0, iy1):
    X, Y = np.meshgrid(np.arange(ix0, ix1 + 1) * STEP,
                       np.arange(iy0, iy1 + 1) * STEP)
    L = math.hypot(x2 - x1, y2 - y1)
    if L < 1e-9:
        return np.hypot(X - x1, Y - y1)
    ux, uy = (x2 - x1) / L, (y2 - y1) / L
    t = np.clip((X - x1) * ux + (Y - y1) * uy, 0, L)
    return np.hypot(X - (x1 + ux * t), Y - (y1 + uy * t))


def stamp_seg(mask, li, x1, y1, x2, y2, inflate, value=True):
    bb = _bbox_cells(min(x1, x2) - inflate, max(x1, x2) + inflate,
                     min(y1, y2) - inflate, max(y1, y2) + inflate)
    if bb is None:
        return
    ix0, ix1, iy0, iy1 = bb
    d = seg_dist_grid(x1, y1, x2, y2, ix0, ix1, iy0, iy1)
    sub = mask[li, iy0:iy1 + 1, ix0:ix1 + 1]
    if value:
        sub |= (d <= inflate)
    else:
        sub &= ~(d <= inflate)


class Board:
    def __init__(self, model_path):
        d = json.load(io.open(model_path, encoding='utf-8'))
        self.raw = d
        self.comps = d['components']
        self.outline = d['outline']
        net_id, names = {}, []
        self.pads = []
        for c in self.comps:
            for p in c['pads']:
                n = p['net'] or ''
                if n not in net_id:
                    net_id[n] = len(names)
                    names.append(n)
                self.pads.append(dict(
                    des=c['designator'], pad=p['padNumber'], net=n, nid=net_id[n],
                    x=p['x'], y=p['y'], layer=p['layer'], shape=p['shape'],
                    rotation=p.get('rotation') or 0, hole=p.get('hole')))
        self.net_id, self.net_names = net_id, names
        self.nets = defaultdict(list)
        for p in self.pads:
            if p['net']:
                self.nets[p['net']].append(p)

    def pad_layers(self, p):
        if p['layer'] == 12:
            return list(range(NL))
        if p['layer'] == 2:
            return [LIDX[2]]
        if p['layer'] == 1:
            return [LIDX[1]]
        return []


def _pad_inside_mask(p, inflate):
    """返回 (ix0,ix1,iy0,iy1, inside_bool) 或 None。"""
    cx, cy, w, h, kind = pad_box(p)
    W, H = w + 2 * inflate, h + 2 * inflate
    bb = _bbox_cells(cx - W / 2, cx + W / 2, cy - H / 2, cy + H / 2)
    if bb is None:
        return None
    ix0, ix1, iy0, iy1 = bb
    X, Y = np.meshgrid(np.arange(ix0, ix1 + 1) * STEP - cx,
                       np.arange(iy0, iy1 + 1) * STEP - cy)
    if kind == 'ELLIPSE':
        inside = (X / (W / 2)) ** 2 + (Y / (H / 2)) ** 2 <= 1.0
    elif kind == 'OVAL':
        if W >= H:
            r, seg = H / 2.0, (W - H) / 2.0
            dx = np.clip(np.abs(X) - seg, 0, None)
            inside = dx ** 2 + Y ** 2 <= r * r
        else:
            r, seg = W / 2.0, (H - W) / 2.0
            dy = np.clip(np.abs(Y) - seg, 0, None)
            inside = X ** 2 + dy ** 2 <= r * r
    else:
        inside = (np.abs(X) <= W / 2) & (np.abs(Y) <= H / 2)
    return ix0, ix1, iy0, iy1, inside


def build_static(b, avoid_bodies=True):
    """构造静态障碍。

    关键语义：pad 净空区按**网络**归属，同网可走（否则走线被自己的焊盘锁死）。
      pad_infl[layer] : int32，-2=无 pad，-1=异网冲突（永久阻挡），>=0 = 该网络可通行
      th_own          : 2D，TH pad 本体网络（换层许可），-2=非 TH
      edge_block      : 2D 板边禁布
    """
    pad_infl = np.full((NL, NY, NX), -2, dtype=np.int32)
    th_own = np.full((NY, NX), -2, dtype=np.int32)

    for p in b.pads:
        nid = p['nid'] if p['net'] else -1      # 无网焊盘按 -1（永久阻挡）
        r = _pad_inside_mask(p, PAD_INFL)
        if r is not None:
            ix0, ix1, iy0, iy1, inside = r
            for li in b.pad_layers(p):
                sub = pad_infl[li, iy0:iy1 + 1, ix0:ix1 + 1]
                cur = sub[inside]
                new = np.where(cur == -2, nid, np.where(cur == nid, nid, -1))
                sub[inside] = new
        # TH pad 本体
        if p['layer'] == 12 and p['net']:
            r2 = _pad_inside_mask(p, 0.0)
            if r2 is not None:
                ix0, ix1, iy0, iy1, inside = r2
                sub = th_own[iy0:iy1 + 1, ix0:ix1 + 1]
                cur = sub[inside]
                new = np.where(cur == -2, nid, np.where(cur == nid, nid, -1))
                sub[inside] = new

    xs = np.arange(NX) * STEP
    ys = np.arange(NY) * STEP
    edge_block = ((xs[None, :] < EDGE_INFL) | (xs[None, :] > BOARD_W - EDGE_INFL) |
                  (ys[:, None] < EDGE_INFL) | (ys[:, None] > BOARD_H - EDGE_INFL))
    for li in range(NL):
        sub = pad_infl[li]
        sub[edge_block] = -1

    body = None
    if avoid_bodies:
        body = np.zeros((NL, NY, NX), dtype=bool)
        for c in b.comps:
            li = LIDX.get(c['layer'])
            if li is None:
                continue
            bb = c['bbox']
            stamp_rect(body, li, bb['minX'], bb['minY'], bb['maxX'], bb['maxY'], BODY_INFL)

    # SMD 焊盘-----禁止放孔区：via 半径 12.01 + 工艺余量 6 = 18mil
    smd_zone = np.zeros((NY, NX), dtype=bool)
    for p in b.pads:
        if p['layer'] == 12:
            continue
        r = _pad_inside_mask(p, 18.0)
        if r is None:
            continue
        ix0, ix1, iy0, iy1, inside = r
        smd_zone[iy0:iy1 + 1, ix0:ix1 + 1] |= inside

    return pad_infl, th_own, body, smd_zone


DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
DCOST = [1.0, 1.0, 1.0, 1.0, 1.41421356, 1.41421356, 1.41421356, 1.41421356]
SQ2 = 1.41421356


class Router:
    def __init__(self, b, pad_infl, th_own, body, via_cost=140.0):
        self.b = b
        self.pad_infl = pad_infl      # int32: -2 无pad / -1 阻挡 / nid 可通行
        self.th_own = th_own
        self.body = body
        self.via_cost = via_cost
        # 静态可通行性（与网络无关）：非 -1 即可
        self.base_ok = (pad_infl != -1)
        self.trk = np.zeros((NL, NY, NX), dtype=bool)
        self.trk_net = np.full((NL, NY, NX), -2, dtype=np.int32)
        self.via_use = np.zeros((NY, NX), dtype=bool)
        self.via_net = np.full((NY, NX), -2, dtype=np.int32)
        # via 对走线的避让区（21 mil，含 VIA_TRK_INFL），按网络归属
        self.via_block = np.full((NL, NY, NX), -2, dtype=np.int32)
        # SMD 焊盘本体：禁止在此放孔（via-in-pad 工艺违规）
        self.smd_zone = np.zeros((NY, NX), dtype=bool)
        self.results = {}
        self.failed = {}
        self.stats = []

    def ok_mask(self, nid):
        ok = self.base_ok.copy()
        # 异网 pad 净空 -> 阻挡（-1 已挡；这里是"别的网的净空"）
        ok &= (self.pad_infl == -2) | (self.pad_infl == nid)
        # 已布线
        ok &= (~self.trk) | (self.trk_net == nid)
        ok &= (self.via_block == -2) | (self.via_block == nid)
        if self.body is not None:
            ok[LIDX[1]] &= ~self.body[LIDX[1]]
            ok[LIDX[2]] &= ~self.body[LIDX[2]]
        return ok

    def stamp_via_block(self, nid, iy, ix):
        """把 via 的走线避让区写入 via_block（via 半径 + 线半宽 + 净空）。"""
        x, y = ix * STEP, iy * STEP
        bb = _bbox_cells(x - VIA_TRK_INFL, x + VIA_TRK_INFL,
                         y - VIA_TRK_INFL, y + VIA_TRK_INFL)
        if bb is None:
            return
        ix0, ix1, iy0, iy1 = bb
        d = seg_dist_grid(x, y, x, y, ix0, ix1, iy0, iy1)
        inside = d <= VIA_TRK_INFL
        for li in range(NL):
            sub = self.via_block[li, iy0:iy1 + 1, ix0:ix1 + 1]
            cur = sub[inside]
            sub[inside] = np.where(cur == -2, nid, np.where(cur == nid, nid, -1))

    def via_spot_ok(self, nid, iy, ix):
        """该格点放 via 是否与异网 pad/track/via 冲突（via 半径 12.01，需 5.98 净空）。"""
        x, y = ix * STEP, iy * STEP
        if (x < VIA_EDGE_INFL or x > BOARD_W - VIA_EDGE_INFL or
                y < VIA_EDGE_INFL or y > BOARD_H - VIA_EDGE_INFL):
            return False
        # 已占用过孔
        if self.via_use[iy, ix] and self.via_net[iy, ix] != nid:
            return False
        # 禁止 via-in-pad
        if self.smd_zone[iy, ix]:
            return False
        bb = _bbox_cells(x - VIA_PAD_INFL, x + VIA_PAD_INFL,
                         y - VIA_PAD_INFL, y + VIA_PAD_INFL)
        if bb is None:
            return False
        ix0, ix1, iy0, iy1 = bb
        sub = self.pad_infl[:, iy0:iy1 + 1, ix0:ix1 + 1]
        if np.any((sub != -2) & (sub != nid)):
            return False
        # 禁止在本网焊盘的**膨胀区**放孔（那里不是物理铜，会虚接）
        own = self.pad_infl[:, iy, ix]
        if np.any(own == nid):
            # 该格点本身在某个焊盘的膨胀区内 -> 必须同时是焊盘本体才允许
            if self.th_own[iy, ix] != nid:
                return False
        # 走线：需要 21 mil（via 半径 12.01 + 线半宽 3 + 净空 5.98）
        bb2 = _bbox_cells(x - VIA_TRK_INFL, x + VIA_TRK_INFL,
                          y - VIA_TRK_INFL, y + VIA_TRK_INFL)
        if bb2 is not None:
            jx0, jx1, jy0, jy1 = bb2
            sub2 = self.trk[:, jy0:jy1 + 1, jx0:jx1 + 1]
            net2 = self.trk_net[:, jy0:jy1 + 1, jx0:jx1 + 1]
            if np.any(sub2 & (net2 != nid)):
                return False
        subv = self.via_use[iy0:iy1 + 1, ix0:ix1 + 1]
        netv = self.via_net[iy0:iy1 + 1, ix0:ix1 + 1]
        if np.any(subv & (netv != nid)):
            return False
        return True

    def astar(self, nid, start, goal, ok, start_layers=None, goal_layers=None,
              margin_extra=120.0, max_expand=600000):
        sx, sy = start
        gx, gy = goal
        six = min(max(int(round(sx / STEP)), 0), NX - 1)
        siy = min(max(int(round(sy / STEP)), 0), NY - 1)
        gix = min(max(int(round(gx / STEP)), 0), NX - 1)
        giy = min(max(int(round(gy / STEP)), 0), NY - 1)

        span = math.hypot(gx - sx, gy - sy)
        mg = int((margin_extra + 0.25 * span) / STEP)
        bx0 = max(0, min(six, gix) - mg); bx1 = min(NX - 1, max(six, gix) + mg)
        by0 = max(0, min(siy, giy) - mg); by1 = min(NY - 1, max(siy, giy) + mg)

        g = np.full(TOTAL, np.inf, dtype=np.float32)
        parent = np.full(TOTAL, -1, dtype=np.int32)
        closed = np.zeros(TOTAL, dtype=bool)
        okf = ok.ravel()

        def idx(li, iy, ix):
            return (li * NY + iy) * NX + ix

        h0 = (abs(six - gix) + abs(siy - giy)) * STEP
        pq = []
        cand_s = range(NL) if start_layers is None else start_layers
        starts = [li for li in cand_s if ok[li, siy, six]]
        if not starts:
            starts = [li for li in cand_s if self.th_own[siy, six] == nid]
        if not starts:
            return None
        goal_set = None if goal_layers is None else set(goal_layers)
        for li in starts:
            s = idx(li, siy, six)
            g[s] = 0.0
            heapq.heappush(pq, (h0, 0.0, s))

        thown = self.th_own
        exp = 0
        goal_state = -1
        while pq:
            f, gc, s = heapq.heappop(pq)
            if closed[s]:
                continue
            closed[s] = True
            exp += 1
            if exp > max_expand:
                return None
            li = s // (NY * NX)
            rem = s - li * NY * NX
            iy = rem // NX
            ix = rem - iy * NX
            if iy == giy and ix == gix and (goal_set is None or li in goal_set):
                goal_state = s
                break
            base = li * NY * NX
            # 同层 8 邻域
            for k, (dx, dy) in enumerate(DIRS):
                nx_, ny_ = ix + dx, iy + dy
                if nx_ < bx0 or nx_ > bx1 or ny_ < by0 or ny_ > by1:
                    continue
                ns = base + ny_ * NX + nx_
                if not okf[ns] or closed[ns]:
                    continue
                ng = gc + DCOST[k] * STEP
                if ng < g[ns]:
                    g[ns] = ng
                    parent[ns] = s
                    hh = (abs(nx_ - gix) + abs(ny_ - giy)) * STEP
                    heapq.heappush(pq, (ng + hh, ng, ns))
            # 换层：只允许在**焊盘本体**（物理铜柱）内，膨胀区不行
            if thown[iy, ix] == nid:
                cost = 2.0
                for lj in range(NL):
                    if lj == li:
                        continue
                    ns = lj * NY * NX + iy * NX + ix
                    if not okf[ns] or closed[ns]:
                        continue
                    ng = gc + cost
                    if ng < g[ns]:
                        g[ns] = ng
                        parent[ns] = s
                        hh = (abs(ix - gix) + abs(iy - giy)) * STEP
                        heapq.heappush(pq, (ng + hh, ng, ns))
            elif self.via_spot_ok(nid, iy, ix):
                for lj in range(NL):
                    if lj == li:
                        continue
                    ns = lj * NY * NX + iy * NX + ix
                    if not okf[ns] or closed[ns]:
                        continue
                    ng = gc + self.via_cost
                    if ng < g[ns]:
                        g[ns] = ng
                        parent[ns] = s
                        hh = (abs(ix - gix) + abs(iy - giy)) * STEP
                        heapq.heappush(pq, (ng + hh, ng, ns))

        if goal_state < 0:
            return None
        path = []
        s = goal_state
        while s >= 0:
            li = s // (NY * NX)
            rem = s - li * NY * NX
            iy = rem // NX
            ix = rem - iy * NX
            path.append((li, ix * STEP, iy * STEP))
            s = int(parent[s])
        path.reverse()
        return path


def seg_ok(ok, li, x1, y1, x2, y2, inflate=TRK_INFL):
    """线段（膨胀 inflate）经过的所有格点是否都可走。"""
    bb = _bbox_cells(min(x1, x2) - inflate, max(x1, x2) + inflate,
                     min(y1, y2) - inflate, max(y1, y2) + inflate)
    if bb is None:
        return True
    ix0, ix1, iy0, iy1 = bb
    d = seg_dist_grid(x1, y1, x2, y2, ix0, ix1, iy0, iy1)
    sub = ok[li, iy0:iy1 + 1, ix0:ix1 + 1]
    return bool(np.all(sub[d <= inflate]))


def simplify(path, ok=None, th_own=None, nid=None):
    """路径 -> (segs, vias)。先视线拉直（可选），再同方向合并。"""
    if not path:
        return [], []
    chunks = []
    cur_li, cur = path[0][0], [(path[0][1], path[0][2])]
    vias = []
    for k in range(1, len(path)):
        li, x, y = path[k]
        if li != cur_li:
            chunks.append((cur_li, cur))
            # 只有换层点落在**同网 TH 焊盘本体**内才免过孔
            x0_, y0_ = cur[-1]
            i_, j_ = int(round(y0_ / STEP)), int(round(x0_ / STEP))
            legal_pad = (th_own is not None and nid is not None and
                         0 <= i_ < th_own.shape[0] and 0 <= j_ < th_own.shape[1] and
                         th_own[i_, j_] == nid)
            if not legal_pad:
                vias.append(cur[-1])
            cur_li, cur = li, [(x, y)]
        else:
            cur.append((x, y))
    chunks.append((cur_li, cur))

    segs = []
    for li, pts in chunks:
        if ok is not None and len(pts) > 2:
            # 只允许 0° / 45° / 90° 的拉直跳（用户规则：只允许 H/V/45°）
            keep = [pts[0]]
            i, n = 0, len(pts)
            while i < n - 1:
                j = n - 1
                found = False
                while j > i + 1:
                    dx = pts[j][0] - pts[i][0]
                    dy = pts[j][1] - pts[i][1]
                    ax, ay = abs(dx), abs(dy)
                    legal = (ax < 1e-9) or (ay < 1e-9) or (abs(ax - ay) < 1e-9)
                    if legal and seg_ok(ok, li, pts[i][0], pts[i][1], pts[j][0], pts[j][1]):
                        found = True
                        break
                    j -= 1
                keep.append(pts[j])
                i = j
            pts = keep
        if len(pts) < 2:
            continue
        x0, y0 = pts[0]
        px, py = x0, y0
        dprev = None
        for k in range(1, len(pts)):
            x, y = pts[k]
            dx, dy = x - px, y - py
            g = math.gcd(abs(int(dx)), abs(int(dy))) or 1
            d = (dx // g, dy // g)
            if dprev is None:
                dprev = d
            elif d != dprev:
                segs.append((li, x0, y0, px, py))
                x0, y0 = px, py
                dprev = d
            px, py = x, y
        segs.append((li, x0, y0, px, py))
    segs = [s for s in segs if (s[1], s[2]) != (s[3], s[4])]
    # 强制所有段为 H / V / 45°：非法的拆成 45° + H/V 两段
    out = []
    for (li, x1, y1, x2, y2) in segs:
        dx, dy = x2 - x1, y2 - y1
        ax, ay = abs(dx), abs(dy)
        if ax < 1e-9 or ay < 1e-9 or abs(ax - ay) < 1e-9:
            out.append((li, x1, y1, x2, y2))
            continue
        d = min(ax, ay)
        sx = math.copysign(d, dx); sy = math.copysign(d, dy)
        mx, my = x1 + sx, y1 + sy
        out.append((li, x1, y1, mx, my))
        out.append((li, mx, my, x2, y2))
    return out, vias


def mst_edges(pts):
    n = len(pts)
    if n <= 1:
        return []
    e = []
    for i in range(n):
        for j in range(i + 1, n):
            e.append((math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1]), i, j))
    e.sort()
    par = list(range(n))

    def find(a):
        while par[a] != a:
            par[a] = par[par[a]]
            a = par[a]
        return a
    out = []
    for d, i, j in e:
        ri, rj = find(i), find(j)
        if ri != rj:
            par[ri] = rj
            out.append((i, j))
    return out


def classify(b, n):
    des = {p['des'][:3].rstrip('0123456789') for p in b.nets[n]}
    if des <= {'LED', 'Q', 'R'}:
        return 'LED'
    if 'J' in des:
        return 'J1'
    return 'IC'


def route_all(model_path, out_path, avoid_bodies=True, limit=0, log_every=10,
              via_cost=140.0):
    b = Board(model_path)
    t0 = time.time()
    pad_infl, th_own, body, smd_zone = build_static(b, avoid_bodies)
    print(f'[grid] {NX}x{NY}x{NL} = {TOTAL/1e6:.2f}M cells | pads={len(b.pads)} '
          f'nets={len(b.nets)} | build {time.time()-t0:.1f}s', flush=True)

    cand = [n for n in b.nets if n not in POWER and len(b.nets[n]) >= 2]

    def constraint(n):
        """0 = 全部 SMD(只能底层) / 1 = 含 SMD / 2 = 全通孔(任意层)"""
        ps = b.nets[n]
        nsmd = sum(1 for p in ps if p['layer'] != 12)
        if nsmd == 0:
            return 2
        if nsmd == len(ps):
            return 0
        return 1

    def key(n):
        ps = b.nets[n]
        xs = [p['x'] for p in ps]; ys = [p['y'] for p in ps]
        span = math.hypot(max(xs) - min(xs), max(ys) - min(ys))
        # 受限网先布（底层空间最稀缺），同约束内先短后长
        return (constraint(n), span, -len(ps), n)
    cand.sort(key=key)
    # +VLED 必须最先：它需要一整条竖直走廊，晚了就被信号线切碎
    if '+VLED' in cand:
        cand = ['+VLED'] + [x for x in cand if x != '+VLED']
    if limit:
        cand = cand[:limit]
    print(f'[order] {len(cand)} nets to route', flush=True)

    R = Router(b, pad_infl, th_own, body, via_cost=via_cost)
    R.smd_zone = smd_zone
    for i, n in enumerate(cand):
        nid = b.net_id[n]
        pts = [(p['x'], p['y'], p) for p in b.nets[n]]
        if n == 'GND':
            # GND: SMD 焊盘 + 每颗 SMD 最近的 TH 焊盘（其余 TH 靠铺铜连）
            smd = [p for p in b.nets[n] if p['layer'] != 12]
            ths = [p for p in b.nets[n] if p['layer'] == 12]
            keep = list(smd)
            for sp in smd:
                best = min(ths, key=lambda t: math.hypot(t['x'] - sp['x'], t['y'] - sp['y']))
                if best not in keep:
                    keep.append(best)
            pts = [(p['x'], p['y'], p) for p in keep]
        elif n == '+VLED':
            # +VLED: 14 个 R 焊盘按 y 串成一条链（链式，不用 MST），再接 J1
            smd = sorted([p for p in b.nets[n] if p['layer'] != 12], key=lambda q: q['y'])
            ths = sorted([p for p in b.nets[n] if p['layer'] == 12], key=lambda q: q['y'])
            pts = [(p['x'], p['y'], p) for p in smd]
            CHAIN_NET = n
        else:
            pts = [(p['x'], p['y'], p) for p in b.nets[n]]
        if n == '+VLED':
            edges = [(i, i + 1) for i in range(len(pts) - 1)]
        else:
            edges = mst_edges(pts)
        ok = R.ok_mask(nid)
        segs_all, vias_all = [], []
        fail = None
        for (a, c) in edges:
            t1 = time.time()
            sa, sc = pts[a][2], pts[c][2]
            path = R.astar(nid, (pts[a][0], pts[a][1]), (pts[c][0], pts[c][1]), ok,
                           start_layers=b.pad_layers(sa),
                           goal_layers=b.pad_layers(sc))
            if path is None:
                fail = f'edge {pts[a][2]["des"]}.{pts[a][2]["pad"]}->{pts[c][2]["des"]}.{pts[c][2]["pad"]}'
                break
            segs, vias = simplify(path, ok, R.th_own, nid)
            segs_all.extend(segs)
            vias_all.extend(vias)
            for (li, x1, y1, x2, y2) in segs:
                stamp_seg(R.trk, li, x1, y1, x2, y2, TRK_INFL, True)
                # 记录网络
                bb = _bbox_cells(min(x1, x2) - TRK_INFL, max(x1, x2) + TRK_INFL,
                                 min(y1, y2) - TRK_INFL, max(y1, y2) + TRK_INFL)
                if bb:
                    ix0, ix1, iy0, iy1 = bb
                    d = seg_dist_grid(x1, y1, x2, y2, ix0, ix1, iy0, iy1)
                    sub = R.trk_net[li, iy0:iy1 + 1, ix0:ix1 + 1]
                    sub[d <= TRK_INFL] = nid
            for (vx, vy) in vias:
                vi_, vj_ = int(round(vy / STEP)), int(round(vx / STEP))
                R.via_use[vi_, vj_] = True
                R.via_net[vi_, vj_] = nid
                R.stamp_via_block(nid, vi_, vj_)
            ok = R.ok_mask(nid)
        # +VLED 链布完后接 J1：只接最近的那个 TH 焊盘
        if (not fail) and n == '+VLED':
            smd = [p for p in b.nets[n] if p['layer'] != 12]
            ths = [p for p in b.nets[n] if p['layer'] == 12]
            for tp in ths:
                nearest = min(smd, key=lambda q: math.hypot(q['x'] - tp['x'], q['y'] - tp['y']))
                src = (nearest['x'], nearest['y'])
                path = R.astar(nid, src, (tp['x'], tp['y']), ok,
                               start_layers=[LIDX[2]], goal_layers=b.pad_layers(tp),
                               margin_extra=1400.0, max_expand=6000000)
                if path is None:
                    print('   VLED->J1.%s FAIL' % tp['pad'], flush=True)
                    continue
                segs, vias = simplify(path, ok, R.th_own, nid)
                segs_all.extend(segs)
                vias_all.extend(vias)
                for (li_, x1, y1, x2, y2) in segs:
                    stamp_seg(R.trk, li_, x1, y1, x2, y2, TRK_INFL, True)
                    bb = _bbox_cells(min(x1, x2) - TRK_INFL, max(x1, x2) + TRK_INFL,
                                     min(y1, y2) - TRK_INFL, max(y1, y2) + TRK_INFL)
                    if bb:
                        ix0, ix1, iy0, iy1 = bb
                        dd = seg_dist_grid(x1, y1, x2, y2, ix0, ix1, iy0, iy1)
                        R.trk_net[li_, iy0:iy1 + 1, ix0:ix1 + 1][dd <= TRK_INFL] = nid
                for (vx, vy) in vias:
                    i_, j_ = int(round(vy / STEP)), int(round(vx / STEP))
                    R.via_use[i_, j_] = True
                    R.via_net[i_, j_] = nid
                    R.stamp_via_block(nid, i_, j_)
                ok = R.ok_mask(nid)
                print('   VLED->J1.%s ok segs=%d vias=%d' % (tp['pad'], len(segs), len(vias)), flush=True)
        dt = time.time() - t1
        if fail:
            R.failed[n] = fail
            print(f'  [{i+1}/{len(cand)}] FAIL {n[:52]}  ({fail})  {dt:.1f}s', flush=True)
        else:
            R.results[n] = dict(lines=segs_all, vias=vias_all)
            R.stats.append((n, len(segs_all), len(vias_all), dt))
            if (i + 1) % log_every == 0:
                print(f'  [{i+1}/{len(cand)}] ok {n[:46]} segs={len(segs_all)} '
                      f'vias={len(vias_all)} {dt:.1f}s | tot {time.time()-t0:.0f}s', flush=True)

    print(f'\n[done] ok={len(R.results)} fail={len(R.failed)} '
          f'{time.time()-t0:.0f}s', flush=True)
    for n, why in R.failed.items():
        print('   FAILED:', n, '|', why)
    dump_plan(R, out_path)
    return b, R


def dump_plan(R, out_path):
    plan = []
    for n, r in R.results.items():
        plan.append(dict(
            net=n, width=TRACK_W,
            lines=[dict(Layer=LAYERS[li], X1=round(x1, 3), Y1=round(y1, 3),
                        X2=round(x2, 3), Y2=round(y2, 3))
                   for (li, x1, y1, x2, y2) in r['lines']],
            vias=[[round(x, 3), round(y, 3)] for x, y in r['vias']],
            failed=False))
    for n in R.failed:
        plan.append(dict(net=n, width=TRACK_W, lines=[], vias=[], failed=True))
    with io.open(out_path, 'w', encoding='utf-8') as f:
        json.dump(plan, f, ensure_ascii=False)
    print(f'[plan] {out_path} nets={len(plan)} '
          f'lines={sum(len(p["lines"]) for p in plan)} '
          f'vias={sum(len(p["vias"]) for p in plan)}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201\b1_model.json')
    ap.add_argument('--out', default=r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201\b1_plan.json')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--bodies', action='store_true')
    ap.add_argument('--via-cost', type=float, default=140.0)
    a = ap.parse_args()
    route_all(a.model, a.out, avoid_bodies=a.bodies, limit=a.limit, via_cost=a.via_cost)
