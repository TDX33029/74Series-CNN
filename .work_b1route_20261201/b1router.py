#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-1 六层布线器（离线）。

几何约定（全部来自现场 dump，不套表）：
  * pad.layer == 12 -> 通孔(TH)，物理贯通 L1..L6，可在其铜区内换层，零过孔
  * pad.layer == 1/2 -> SMD，只能在该层接触
  * pad.shape = ['ELLIPSE',w,h] / ['OVAL',w,h] / ['RECT',w,h,r]，w/h 为**未旋转**尺寸，
    需按 pad.rotation 旋转 90/180/270

真实 DRC 规则（pcb dump rules.spacingMil）：
  Track-Track 4.02 | Track-Pad 5.98 | Track-Hole 6.93 | Track-Outline 11.8
  Via-Pad 5.98 | Via-Via 5.98 | Via-Track 5.98 | Via-Outline 11.8
  via 外径 24.02 (r=12.01)，track 默认 10 / 最小 5

栅格膨胀（STEP=4mil，向上取整到格，保守）：
  track vs pad   : 8.98 -> 12mil (3格)
  track vs track : 10.02 -> 12mil (3格)
  via vs pad     : 17.99 -> 20mil (5格)
  via vs track   : 20.99 -> 24mil (6格)
  via vs outline : 23.81 -> 24mil (6格)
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
TRACK_HW = TRACK_W / 2.0
PAD_CLR = 5.98
TRACK_CLR = 4.02
EDGE_CLR = 11.8
VIA_D = 24.02
VIA_R = VIA_D / 2.0

INFL_PAD = 12.0     # track centre -> pad edge  (need 8.98)
INFL_TRK = 12.0     # track centre -> track centre (need 10.02)
INFL_VIA_PAD = 20.0
INFL_VIA_TRK = 24.0
INFL_EDGE = 16.0
INFL_VIA_EDGE = 24.0

POWER = {'GND', '+5V', '+VLED'}

# 元件本体（顶层/底层走线时避让；内层不避让 —— 内层在元件下方走线是标准做法）
BODY_INFL = 6.0


def rot_size(w, h, rot):
    r = int(round(rot or 0)) % 360
    if r in (90, 270):
        return h, w
    return w, h


def pad_shape_box(pad):
    """返回 (cx, cy, w, h, kind, corner) —— w/h 已按 pad.rotation 旋转。"""
    sh = pad['shape']
    kind = sh[0]
    w, h = sh[1], sh[2]
    corner = sh[3] if len(sh) > 3 else 0.0
    w, h = rot_size(w, h, pad.get('rotation') or 0)
    return pad['x'], pad['y'], w, h, kind, corner


def cells_in_bbox(x0, x1, y0, y1):
    ix0 = max(0, int(math.floor(x0 / STEP)))
    ix1 = min(NX - 1, int(math.ceil(x1 / STEP)))
    iy0 = max(0, int(math.floor(y0 / STEP)))
    iy1 = min(NY - 1, int(math.ceil(y1 / STEP)))
    if ix1 < ix0 or iy1 < iy0:
        return None
    return ix0, ix1, iy0, iy1


def mark_pad(mask, layer_idx, pad, inflate, value=True, netarr=None, netid=None):
    """在 mask[layer_idx] 上标记 pad 膨胀区。"""
    cx, cy, w, h, kind, corner = pad_shape_box(pad)
    W, H = w + 2 * inflate, h + 2 * inflate
    bb = cells_in_bbox(cx - W / 2, cx + W / 2, cy - H / 2, cy + H / 2)
    if bb is None:
        return
    ix0, ix1, iy0, iy1 = bb
    xs = np.arange(ix0, ix1 + 1) * STEP
    ys = np.arange(iy0, iy1 + 1) * STEP
    X, Y = np.meshgrid(xs - cx, ys - cy)
    if kind == 'ELLIPSE':
        a, b = W / 2.0, H / 2.0
        inside = (X / a) ** 2 + (Y / b) ** 2 <= 1.0
    elif kind == 'OVAL':
        # 胶囊：短边为半径，长边方向两端各缩 (长-短)/2
        if W >= H:
            r = H / 2.0
            seg = (W - H) / 2.0
            dx = np.clip(np.abs(X) - seg, 0, None)
            inside = dx ** 2 + Y ** 2 <= r * r
        else:
            r = W / 2.0
            seg = (H - W) / 2.0
            dy = np.clip(np.abs(Y) - seg, 0, None)
            inside = X ** 2 + dy ** 2 <= r * r
    else:  # RECT
        inside = (np.abs(X) <= W / 2.0) & (np.abs(Y) <= H / 2.0)
    sub = mask[layer_idx, iy0:iy1 + 1, ix0:ix1 + 1]
    if value:
        sub |= inside
    else:
        sub &= ~inside
    if netarr is not None:
        sn = netarr[layer_idx, iy0:iy1 + 1, ix0:ix1 + 1]
        if netid is None:
            sn[inside] = -1          # 无网/冲突 -> 永久障碍
        else:
            sn[inside] = netid


def raster_line(mask, layer_idx, x1, y1, x2, y2, inflate, value=True):
    """把一条线（膨胀后）栅格化进 mask。"""
    L = math.hypot(x2 - x1, y2 - y1)
    bb = cells_in_bbox(min(x1, x2) - inflate, max(x1, x2) + inflate,
                       min(y1, y2) - inflate, max(y1, y2) + inflate)
    if bb is None:
        return
    ix0, ix1, iy0, iy1 = bb
    xs = np.arange(ix0, ix1 + 1) * STEP
    ys = np.arange(iy0, iy1 + 1) * STEP
    X, Y = np.meshgrid(xs, ys)
    if L < 1e-9:
        d = np.hypot(X - x1, Y - y1)
    else:
        ux, uy = (x2 - x1) / L, (y2 - y1) / L
        t = np.clip((X - x1) * ux + (Y - y1) * uy, 0, L)
        d = np.hypot(X - (x1 + ux * t), Y - (y1 + uy * t))
    inside = d <= inflate
    sub = mask[layer_idx, iy0:iy1 + 1, ix0:ix1 + 1]
    if value:
        sub |= inside
    else:
        sub &= ~inside


class Board:
    def __init__(self, model_path):
        d = json.load(io.open(model_path, encoding='utf-8'))
        self.raw = d
        self.comps = d['components']
        self.outline = d['outline']
        self.pads = []
        self.net_names = []
        net_id = {}
        for c in self.comps:
            for p in c['pads']:
                n = p['net'] or ''
                if n not in net_id:
                    net_id[n] = len(self.net_names)
                    self.net_names.append(n)
                self.pads.append(dict(
                    des=c['designator'], pad=p['padNumber'], net=n, nid=net_id[n],
                    x=p['x'], y=p['y'], layer=p['layer'],
                    shape=p['shape'], rotation=p.get('rotation') or 0,
                    hole=p.get('hole'), comp_layer=c['layer'], comp_rot=c['rotation'],
                    bbox=c['bbox']))
        self.net_id = net_id
        self.nets = defaultdict(list)
        for p in self.pads:
            if p['net']:
                self.nets[p['net']].append(p)

    def outline_poly(self):
        return [(float(a), float(b)) for a, b in self.outline['points']]


def build_static(board, avoid_bodies=True):
    """构造静态障碍：pad 膨胀区（分网络）+ 板边 + 可选元件本体。"""
    pad_block = np.zeros((NL, NY, NX), dtype=bool)
    pad_net = np.full((NL, NY, NX), -2, dtype=np.int32)   # -2 = 无 pad
    th_net = np.full((NL, NY, NX), -2, dtype=np.int32)    # TH pad 内核（换层用）

    for p in board.pads:
        if p['layer'] == 12:
            targets = range(NL)
        elif p['layer'] == 2:
            targets = [LIDX[2]]
        elif p['layer'] == 1:
            targets = [LIDX[1]]
        else:
            continue
        nid = p['nid'] if p['net'] else None
        for li in targets:
            mark_pad(pad_block, li, p, INFL_PAD, True, pad_net, nid)
            # TH 内核：不膨胀，作为换层许可区
            if p['layer'] == 12 and nid is not None:
                mark_pad(th_net, li, p, 0.0, True, th_net, nid)

    # 板边
    xs = np.arange(NX) * STEP
    ys = np.arange(NY) * STEP
    edge = ((xs[None, :] < INFL_EDGE) | (xs[None, :] > BOARD_W - INFL_EDGE) |
            (ys[:, None] < INFL_EDGE) | (ys[:, None] > BOARD_H - INFL_EDGE))
    for li in range(NL):
        pad_block[li] |= edge

    body = None
    if avoid_bodies:
        body = np.zeros((NL, NY, NX), dtype=bool)
        for c in board.comps:
            b = c['bbox']
            li = LIDX.get(c['layer'])
            if li is None:
                continue
            mark_rect(body, li, b['minX'], b['minY'], b['maxX'], b['maxY'], BODY_INFL)

    return pad_block, pad_net, th_net, body


def mark_rect(mask, layer_idx, x0, y0, x1, y1, inflate):
    bb = cells_in_bbox(x0 - inflate, x1 + inflate, y0 - inflate, y1 + inflate)
    if bb is None:
        return
    ix0, ix1, iy0, iy1 = bb
    xs = np.arange(ix0, ix1 + 1) * STEP
    ys = np.arange(iy0, iy1 + 1) * STEP
    X, Y = np.meshgrid(xs, ys)
    inside = ((X >= x0 - inflate) & (X <= x1 + inflate) &
              (Y >= y0 - inflate) & (Y <= y1 + inflate))
    mask[layer_idx, iy0:iy1 + 1, ix0:ix1 + 1] |= inside


def mst_edges(pts):
    """返回 MST 边（按距离升序）。pts = [(x,y,pad)]"""
    n = len(pts)
    if n <= 1:
        return []
    edges = []
    for i in range(n):
        for j in range(i + 1, n):
            d = math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1])
            edges.append((d, i, j))
    edges.sort()
    parent = list(range(n))

    def find(a):
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a
    out = []
    for d, i, j in edges:
        ri, rj = find(i), find(j)
        if ri != rj:
            parent[ri] = rj
            out.append((i, j))
    return out


DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
DIR_COST = [1.0, 1.0, 1.0, 1.0, 1.41421356, 1.41421356, 1.41421356, 1.41421356]


class Router:
    def __init__(self, board, pad_block, pad_net, th_net, body,
                 use_vias=True, via_cost=90.0, layer_pen=0.0):
        self.b = board
        self.pad_block = pad_block
        self.pad_net = pad_net
        self.th_net = th_net
        self.body = body
        self.use_vias = use_vias
        self.via_cost = via_cost
        self.layer_pen = layer_pen

        self.trk = np.zeros((NL, NY, NX), dtype=bool)
        self.trk_net = np.full((NL, NY, NX), -2, dtype=np.int32)
        self.via = np.zeros((NY, NX), dtype=bool)
        self.via_net = np.full((NY, NX), -2, dtype=np.int32)
        self.results = {}   # net -> dict(lines=[(li,x1,y1,x2,y2)], vias=[(x,y)])
        self.failed = {}

    # ---------- occupancy ----------
    def blocked_for(self, nid, allow_body=True):
        """返回该网络可走的布尔掩码 (NL,NY,NX)。True = 可走。"""
        ok = ~self.pad_block
        ok |= (self.pad_net == nid)          # 本网 pad 区域可进
        # 已布线的线
        ok &= (~self.trk) | (self.trk_net == nid)
        # 过孔
        ok &= (~self.via) | (self.via_net == nid)
        if self.body is not None:
            # 本体只在顶层/底层生效
            ok[LIDX[1]] &= ~self.body[LIDX[1]]
            ok[LIDX[2]] &= ~self.body[LIDX[2]]
        return ok

    def _via_ok(self, nid, iy, ix):
        """检查在格点放 via 是否合法（相对当前已布线/焊盘）。"""
        if self.via[iy, ix] and self.via_net[iy, ix] != nid:
            return False
        # via 对 pad：已用 INFL_VIA_PAD 预计算不便，这里用较粗的检查：
        # 若该格点在 track 可用区之外（pad 12mil 内），则 via 必违规
        return True

    # ---------- A* ----------
    def astar(self, nid, start, goal, ok, max_expand=400000):
        """start/goal = (x,y)。返回 [(li,x,y)...] 或 None。"""
        sx, sy = start
        gx, gy = goal
        six = int(round(sx / STEP)); siy = int(round(sy / STEP))
        gix = int(round(gx / STEP)); giy = int(round(gy / STEP))
        six = min(max(six, 0), NX - 1); siy = min(max(siy, 0), NY - 1)
        gix = min(max(gix, 0), NX - 1); giy = min(max(giy, 0), NY - 1)

        INF = float('inf')
        g = np.full((NL, NY, NX), INF, dtype=np.float32)
        par = {}
        # 起点：允许在所有层（起点是 TH pad 或 SMD pad）
        starts = []
        for li in range(NL):
            if ok[li, siy, six]:
                starts.append(li)
        if not starts:
            # 放宽：起点 pad 内核一定可进
            for li in range(NL):
                if self.th_net[li, siy, six] == nid or not self.pad_block[li, siy, six]:
                    starts.append(li)
        if not starts:
            return None

        h0 = (abs(six - gix) + abs(siy - giy)) * STEP
        pq = []
        for li in starts:
            g[li, siy, six] = 0.0
            heapq.heappush(pq, (h0, 0.0, li, siy, six, -1))
        seen = np.zeros((NL, NY, NX), dtype=bool)
        exp = 0
        best = None
        while pq:
            f, gc, li, iy, ix, pli = heapq.heappop(pq)
            if seen[li, iy, ix]:
                continue
            seen[li, iy, ix] = True
            par[(li, iy, ix)] = pli
            exp += 1
            if exp > max_expand:
                return None
            if iy == giy and ix == gix:
                best = (li, iy, ix)
                break
            # 同层移动
            for (dx, dy), dc in zip(DIRS, DIR_COST):
                nx_, ny_ = ix + dx, iy + dy
                if nx_ < 0 or nx_ >= NX or ny_ < 0 or ny_ >= NY:
                    continue
                if not ok[li, ny_, nx_]:
                    continue
                ng = gc + dc * STEP
                if ng < g[li, ny_, nx_]:
                    g[li, ny_, nx_] = ng
                    hh = (abs(nx_ - gix) + abs(ny_ - giy)) * STEP
                    heapq.heappush(pq, (ng + hh, ng, li, ny_, nx_, li))
            # 换层
            if self.th_net[li, iy, ix] == nid:
                for lj in range(NL):
                    if lj == li:
                        continue
                    if not ok[lj, iy, ix]:
                        continue
                    ng = gc + 2.0
                    if ng < g[lj, iy, ix]:
                        g[lj, iy, ix] = ng
                        hh = (abs(ix - gix) + abs(iy - giy)) * STEP
                        heapq.heappush(pq, (ng + hh, ng, lj, iy, ix, li))
            elif self.use_vias:
                # 需要过孔：该点必须离其他 pad/线足够远
                if self._via_spot_free(nid, iy, ix):
                    for lj in range(NL):
                        if lj == li:
                            continue
                        if not ok[lj, iy, ix]:
                            continue
                        ng = gc + self.via_cost
                        if ng < g[lj, iy, ix]:
                            g[lj, iy, ix] = ng
                            hh = (abs(ix - gix) + abs(iy - giy)) * STEP
                            heapq.heappush(pq, (ng + hh, ng, lj, iy, ix, li))
        if best is None:
            return None
        # 回溯
        path = []
        cur = best
        while cur is not None:
            li, iy, ix = cur
            path.append((li, ix * STEP, iy * STEP))
            p = par.get(cur, -1)
            if p == -1:
                break
            if isinstance(p, tuple):
                cur = p
            else:
                cur = (p, iy, ix)
        path.reverse()
        return path

    def _via_spot_free(self, nid, iy, ix):
        x, y = ix * STEP, iy * STEP
        bb = cells_in_bbox(x - INFL_VIA_PAD, x + INFL_VIA_PAD, y - INFL_VIA_PAD, y + INFL_VIA_PAD)
        if bb is None:
            return False
        ix0, ix1, iy0, iy1 = bb
        for li in range(NL):
            sub_block = self.pad_block[li, iy0:iy1 + 1, ix0:ix1 + 1]
            sub_net = self.pad_net[li, iy0:iy1 + 1, ix0:ix1 + 1]
            # 该区域内有异网 pad 膨胀区 -> 太近
            if np.any(sub_block & (sub_net != nid)):
                return False
        return True


def simplify(path):
    """把格点路径压缩成线段：[(li, x1,y1,x2,y2)]"""
    segs = []
    if not path:
        return segs
    cur = path[0]
    li0, x0, y0 = cur
    px, py = x0, y0
    dx_prev = dy_prev = None
    for k in range(1, len(path)):
        li, x, y = path[k]
        if li != li0:
            if (px, py) != (x0, y0) or True:
                segs.append((li0, x0, y0, px, py))
            li0, x0, y0 = li, x, y
            px, py = x, y
            dx_prev = dy_prev = None
            continue
        dx, dy = x - px, y - py
        n = math.gcd(abs(int(dx)), abs(int(dy))) or 1
        d = (dx // n, dy // n)
        if dx_prev is None:
            dx_prev, dy_prev = d
        elif d != (dx_prev, dy_prev):
            segs.append((li0, x0, y0, px, py))
            x0, y0 = px, py
            dx_prev, dy_prev = d
        px, py = x, y
    segs.append((li0, x0, y0, px, py))
    return [s for s in segs if (s[1], s[2]) != (s[3], s[4])]


def run(model_path, out_path, order='priority', use_vias=True, avoid_bodies=True,
        limit_nets=None, log_every=10):
    b = Board(model_path)
    t0 = time.time()
    pad_block, pad_net, th_net, body = build_static(b, avoid_bodies)
    print(f'[grid] {NX}x{NY}x{NL}  pads={len(b.pads)}  nets={len(b.nets)}  '
          f'build {time.time()-t0:.1f}s')

    # 网络分类
    def cls(n):
        des = {p['des'][:3].rstrip('0123456789') for p in b.nets[n]}
        if des <= {'LED', 'Q', 'R'}:
            return 'LED'
        if 'J' in des:
            return 'J1'
        return 'IC'

    cand = [n for n in b.nets if n not in POWER and len(b.nets[n]) >= 2]
    prio = {'IC': 0, 'J1': 1, 'LED': 2}
    def key(n):
        pins = b.nets[n]
        xs = [p['x'] for p in pins]; ys = [p['y'] for p in pins]
        span = math.hypot(max(xs) - min(xs), max(ys) - min(ys))
        return (prio[cls(n)], -span, -len(pins), n)
    cand.sort(key=key)
    if limit_nets:
        cand = cand[:limit_nets]

    R = Router(b, pad_block, pad_net, th_net, body, use_vias=use_vias)
    nfail = 0
    for i, n in enumerate(cand):
        nid = b.net_id[n]
        pins = b.nets[n]
        pts = [(p['x'], p['y'], p) for p in pins]
        edges = mst_edges(pts)
        ok = R.blocked_for(nid)
        allsegs, allvias = [], []
        fail = False
        # 逐条 MST 边布线；端点吸附到最近的已布同网铜
        for (a, bb_) in edges:
            sx, sy = pts[a][0], pts[a][1]
            gx, gy = pts[bb_][0], pts[bb_][1]
            path = R.astar(nid, (sx, sy), (gx, gy), ok)
            if path is None:
                fail = True
                break
            segs = simplify(path)
            allsegs.extend(segs)
            # 标记占用
            for (li, x1, y1, x2, y2) in segs:
                raster_line(R.trk, li, x1, y1, x2, y2, INFL_TRK, True)
                raster_line(R.trk_net, li, x1, y1, x2, y2, 0, False)
                raster_line_net(R.trk_net, li, x1, y1, x2, y2, nid)
            ok = R.blocked_for(nid)
        if fail:
            nfail += 1
            R.failed[n] = 'no path'
            print(f'  [{i+1}/{len(cand)}] FAIL {n}')
        else:
            R.results[n] = dict(lines=allsegs, vias=allvias)
            if (i + 1) % log_every == 0:
                print(f'  [{i+1}/{len(cand)}] ok  {n[:50]}  segs={len(allsegs)}  '
                      f'{time.time()-t0:.0f}s')

    print(f'\n[done] ok={len(R.results)} fail={len(R.failed)}  {time.time()-t0:.0f}s')
    for n in R.failed:
        print('   FAILED:', n)
    dump_plan(b, R, out_path)
    return b, R


def raster_line_net(netarr, li, x1, y1, x2, y2, nid):
    """把线段经过的格点标记为 nid（不膨胀）。"""
    L = math.hypot(x2 - x1, y2 - y1)
    bb = cells_in_bbox(min(x1, x2), max(x1, x2), min(y1, y2), max(y1, y2))
    if bb is None:
        return
    ix0, ix1, iy0, iy1 = bb
    xs = np.arange(ix0, ix1 + 1) * STEP
    ys = np.arange(iy0, iy1 + 1) * STEP
    X, Y = np.meshgrid(xs, ys)
    if L < 1e-9:
        d = np.hypot(X - x1, Y - y1)
    else:
        ux, uy = (x2 - x1) / L, (y2 - y1) / L
        t = np.clip((X - x1) * ux + (Y - y1) * uy, 0, L)
        d = np.hypot(X - (x1 + ux * t), Y - (y1 + uy * t))
    netarr[li, iy0:iy1 + 1, ix0:ix1 + 1][d <= TRACK_HW + 1.0] = nid


def dump_plan(board, R, out_path):
    plan = []
    for n, r in R.results.items():
        lines = [dict(Layer=LAYERS[li], X1=round(x1, 3), Y1=round(y1, 3),
                      X2=round(x2, 3), Y2=round(y2, 3))
                 for (li, x1, y1, x2, y2) in r['lines']]
        plan.append(dict(net=n, width=TRACK_W, lines=lines,
                         vias=[[round(x, 3), round(y, 3)] for x, y in r['vias']],
                         failed=False))
    for n in R.failed:
        plan.append(dict(net=n, width=TRACK_W, lines=[], vias=[], failed=True))
    with io.open(out_path, 'w', encoding='utf-8') as f:
        json.dump(plan, f, ensure_ascii=False)
    tot = sum(len(p['lines']) for p in plan)
    print(f'[plan] {out_path}  nets={len(plan)}  lines={tot}  vias={sum(len(p["vias"]) for p in plan)}')


if __name__ == '__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201\b1_model.json')
    ap.add_argument('--out', default=r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201\b1_plan.json')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--no-vias', action='store_true')
    ap.add_argument('--bodies', action='store_true', help='顶层/底层避让元件本体')
    a = ap.parse_args()
    run(a.model, a.out, use_vias=not a.no_vias, avoid_bodies=a.bodies,
        limit_nets=a.limit or None)
