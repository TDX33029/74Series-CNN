#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R_CONV1-1 offline router v4: 3D A* with vias + straightening.

- all segments are H / V / 45 degrees only
- layer changes only at same-net TH pads (free) or at a legal via (costly)
- vias are recorded in the plan
- after maze search every layer run is straightened greedily (fewest bends)
- LED nets last; GND/+5V/+VLED not routed
"""
import json, io, math, heapq, time, argparse, sys
from collections import defaultdict
import numpy as np

# Python 3.8 兼容：stdout 被重定向到文件时没有 reconfigure（3.7 才加，且 TextIOWrapper
# 只有在交互/管道时才支持）。云端 CentOS7 + py3.8 实测会抛 AttributeError。
try:
    sys.stdout.reconfigure(encoding='utf-8', errors='replace')
except (AttributeError, ValueError):
    pass

BOARD_W, BOARD_H = 3937.008, 3228.346
import os
STEP = float(os.environ.get('ROUTE_STEP', '4'))
NX = int(round(BOARD_W / STEP)) + 1
NY = int(round(BOARD_H / STEP)) + 1
LAYERS = [1, 2, 15, 16, 17, 18]
LIDX = {L: i for i, L in enumerate(LAYERS)}
NL = len(LAYERS)

TRACK_W = 6.0
TRACK_HW = TRACK_W / 2.0
PAD_CLR = 5.98
TRACK_CLR = 4.02
EDGE_CLR = 11.8
VIA_D = 24.02
VIA_R = VIA_D / 2.0
VIA_CLR = 5.98
VIA_VIA_CLR = 5.98

PAD_INFLATE = float(os.environ.get('ROUTE_PAD_INFLATE', '10'))
# The 4-mil raster rounds keep-outs to whole cells, so a plan built with the
# tightest legal values still lands inside the real rule once EDA measures it
# (B07A-1 / B06A-10 both needed 14.5 / 12 / 23).  Repairs pass the tightened
# values through the environment; defaults stay as before so a whole-board
# pass is not sealed shut by the 14.5 track inflation (K63).
TRACK_INFLATE = float(os.environ.get('ROUTE_TRACK_INFLATE', '10.5'))
EDGE_INFLATE = 15.0
VIA_PAD_INFLATE = max(float(os.environ.get('ROUTE_VIA_PAD_INFLATE', '30')),
                       VIA_D / 2.0 + PAD_CLR)   # clamp 到合法下限 17.99（K83）
# 真实规则下限 = VIA_R + PAD_CLR = 12.01 + 5.98 = 17.99（K83）。
# 旧值 30 把 DIP 焊盘旁边的换层逃逸整片封死，而 30 从来不是 DRC 要求。
VIA_PAD_OWN_INFLATE = 18.0                 # >= VIA_R + PAD_CLR (17.99) from pad edge
VIA_TRK_INFLATE = float(os.environ.get(
    'ROUTE_VIA_TRK_INFLATE', str(VIA_R + TRACK_HW + VIA_CLR + 1.0)))  # 22.0 > 20.99
VIA_VIA_INFLATE = VIA_D + VIA_VIA_CLR        # 30.0
VIA_EDGE_INFLATE = VIA_R + EDGE_CLR + 1.0    # 24.8

DIRS = [(1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)]
DCOST = [STEP, STEP, STEP, STEP,
         STEP * math.sqrt(2), STEP * math.sqrt(2),
         STEP * math.sqrt(2), STEP * math.sqrt(2)]
VIA_COST = float(os.environ.get('ROUTE_VIA_COST', '450'))
BEND_COST = 200.0
ASTAR_W = 1.35
PEN_K = 6.0
PEN_R = 45.0
PAD_LAYER_COST = 2.0
MAX_EXPAND = int(os.environ.get('ROUTE_MAX_EXPAND', '8000000'))
# per-call override set by the caller (e.g. a cheap cap during the first pass)
ROUTE_LIMIT = None
DIR_ANG = [0, 180, 90, 270, 45, 315, 135, 225]
ALLOWED = {}
for _d in range(8):
    _a = DIR_ANG[_d]
    ALLOWED[_d] = [e for e in range(8) if min((DIR_ANG[e] - _a) % 360, (_a - DIR_ANG[e]) % 360) <= 45]


def rot_size(w, h, rot):
    return (h, w) if int(round(rot or 0)) % 180 == 90 else (w, h)


def pad_box(pad):
    sh = pad['shape']
    w, h = float(sh[1]), float(sh[2])
    w, h = rot_size(w, h, pad.get('rotation') or 0)
    return pad['x'], pad['y'], w, h, sh[0], (float(sh[3]) if len(sh) > 3 else 0.0)


def cells_bbox(x0, x1, y0, y1):
    ix0 = max(0, int(math.floor(x0 / STEP)))
    ix1 = min(NX - 1, int(math.ceil(x1 / STEP)))
    iy0 = max(0, int(math.floor(y0 / STEP)))
    iy1 = min(NY - 1, int(math.ceil(y1 / STEP)))
    if ix1 < ix0 or iy1 < iy0:
        return None
    return ix0, ix1, iy0, iy1


def mark_pad(mask, netarr, pad, inflate, nid, multi=None):
    cx, cy, w, h, kind, corner = pad_box(pad)
    W, H = w + 2 * inflate, h + 2 * inflate
    bb = cells_bbox(cx - W / 2, cx + W / 2, cy - H / 2, cy + H / 2)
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
    else:
        inside = (np.abs(X) <= W / 2.0) & (np.abs(Y) <= H / 2.0)
    sub = mask[iy0:iy1 + 1, ix0:ix1 + 1]
    prev = sub.copy()
    sub |= inside
    if netarr is not None:
        na = netarr[iy0:iy1 + 1, ix0:ix1 + 1]
        if multi is not None:
            mc = inside & prev & (na != -99) & (na != nid)
            if mc.any():
                multi[iy0:iy1 + 1, ix0:ix1 + 1][mc] = True
        writable = inside & ((~prev) | (na == nid))
        na[writable] = nid


def raster_seg(mask, netarr, x1, y1, x2, y2, inflate, nid):
    bb = cells_bbox(min(x1, x2) - inflate, max(x1, x2) + inflate,
                    min(y1, y2) - inflate, max(y1, y2) + inflate)
    if bb is None:
        return
    ix0, ix1, iy0, iy1 = bb
    xs = np.arange(ix0, ix1 + 1) * STEP
    ys = np.arange(iy0, iy1 + 1) * STEP
    X, Y = np.meshgrid(xs, ys)
    L = math.hypot(x2 - x1, y2 - y1)
    if L < 1e-9:
        d = np.hypot(X - x1, Y - y1)
    else:
        ux, uy = (x2 - x1) / L, (y2 - y1) / L
        t = np.clip((X - x1) * ux + (Y - y1) * uy, 0, L)
        d = np.hypot(X - (x1 + ux * t), Y - (y1 + uy * t))
    inside = d <= inflate
    sub = mask[iy0:iy1 + 1, ix0:ix1 + 1]
    prev = sub.copy()
    sub |= inside
    if netarr is not None:
        na = netarr[iy0:iy1 + 1, ix0:ix1 + 1]
        writable = inside & ((~prev) | (na == nid))
        na[writable] = nid


def mark_disc(mask, netarr, x, y, r, nid):
    bb = cells_bbox(x - r, x + r, y - r, y + r)
    if bb is None:
        return
    ix0, ix1, iy0, iy1 = bb
    X, Y = np.meshgrid(np.arange(ix0, ix1 + 1) * STEP, np.arange(iy0, iy1 + 1) * STEP)
    inside = np.hypot(X - x, Y - y) <= r
    sub = mask[iy0:iy1 + 1, ix0:ix1 + 1]
    prev = sub.copy()
    sub |= inside
    if netarr is not None:
        na = netarr[iy0:iy1 + 1, ix0:ix1 + 1]
        writable = inside & ((~prev) | (na == nid))
        na[writable] = nid


def mark_via(m, x, y, nid):
    # via-via occupancy (2D) and track/via occupancy on every layer
    mark_disc(m['via'], m['via_net'], x, y, VIA_VIA_INFLATE, nid)
    for li in range(NL):
        mark_disc(m['trk'][li], m['trk_net'][li], x, y, VIA_TRK_INFLATE, nid)
        mark_disc(m['via_trk'][li], m['via_trk_net'][li], x, y, VIA_TRK_INFLATE, nid)


class Model:
    def __init__(self, path):
        d = json.load(io.open(path, encoding='utf-8'))
        self.raw = d
        self.comps = d['components']
        self.nets = defaultdict(list)
        self.pads = []
        net_id = {'': 0}
        self.net_names = ['', ]
        for c in self.comps:
            for p in c.get('pads', []):
                n = p.get('net') or ''
                if n not in net_id:
                    net_id[n] = len(self.net_names)
                    self.net_names.append(n)
                self.pads.append(dict(des=c['designator'], pad=p['padNumber'], net=n,
                                      nid=net_id[n], x=p['x'], y=p['y'], layer=p['layer'],
                                      shape=p['shape'], rotation=p.get('rotation') or 0,
                                      comp_layer=c['layer'], bbox=c['bbox']))
                if n:
                    self.nets[n].append(self.pads[-1])
        self.net_id = net_id

    def cls(self, n):
        des = {p['des'].rstrip('0123456789') for p in self.nets[n]}
        if des <= {'LED', 'Q', 'R'}:
            return 'LED'
        if 'J' in des:
            return 'J1'
        return 'IC'


def build_masks(model):
    from scipy import ndimage
    m = {}
    m['pad_block'] = np.zeros((NL, NY, NX), dtype=bool)
    m['pad_net'] = np.full((NL, NY, NX), -99, dtype=np.int16)
    m['pad_multi'] = np.zeros((NL, NY, NX), dtype=bool)
    m['th_net'] = np.full((NL, NY, NX), -99, dtype=np.int16)
    m['via_pad_block'] = np.zeros((NL, NY, NX), dtype=bool)
    m['via_pad_net'] = np.full((NL, NY, NX), -99, dtype=np.int16)
    m['via_pad13_block'] = np.zeros((NL, NY, NX), dtype=bool)
    m['via_pad13_net'] = np.full((NL, NY, NX), -99, dtype=np.int16)
    for p in model.pads:
        if p['layer'] == 12:
            targets = range(NL)
        elif p['layer'] in (1, 2):
            targets = [LIDX[p['layer']]]
        else:
            continue
        for li in targets:
            mark_pad(m['pad_block'][li], m['pad_net'][li], p, PAD_INFLATE, p['nid'], m['pad_multi'][li])
            mark_pad(m['via_pad_block'][li], m['via_pad_net'][li], p, VIA_PAD_INFLATE, p['nid'])
            mark_pad(m['via_pad13_block'][li], m['via_pad13_net'][li], p, VIA_PAD_OWN_INFLATE, p['nid'])
            if p['layer'] == 12:
                mark_pad(m['th_net'][li], None, p, 0.0, p['nid'])
    xs = np.arange(NX) * STEP
    ys = np.arange(NY) * STEP
    m['edge'] = ((xs[None, :] < EDGE_INFLATE) | (xs[None, :] > BOARD_W - EDGE_INFLATE) |
                 (ys[:, None] < EDGE_INFLATE) | (ys[:, None] > BOARD_H - EDGE_INFLATE))
    m['via_edge'] = ((xs[None, :] < VIA_EDGE_INFLATE) | (xs[None, :] > BOARD_W - VIA_EDGE_INFLATE) |
                     (ys[:, None] < VIA_EDGE_INFLATE) | (ys[:, None] > BOARD_H - VIA_EDGE_INFLATE))
    m['trk'] = np.zeros((NL, NY, NX), dtype=bool)
    m['trk_net'] = np.full((NL, NY, NX), -99, dtype=np.int16)
    m['via_trk'] = np.zeros((NL, NY, NX), dtype=bool)
    m['via_trk_net'] = np.full((NL, NY, NX), -99, dtype=np.int16)
    m['via'] = np.zeros((NY, NX), dtype=bool)
    m['via_net'] = np.full((NY, NX), -99, dtype=np.int16)
    # proximity penalty: keep routes out of the narrow pad fields / push them into channels
    copper = np.zeros((NY, NX), dtype=bool)
    for p in model.pads:
        mark_pad(copper, None, p, 0.0, 0)
    dist = ndimage.distance_transform_edt(~copper).astype(np.float32) * STEP
    m['pen'] = (1.0 + PEN_K * np.clip((PEN_R - dist) / PEN_R, 0.0, 1.0)).astype(np.float32)
    return m


def mst_edges(pins):
    n = len(pins)
    if n <= 1:
        return []
    edges = []
    for i in range(n):
        for j in range(i + 1, n):
            dx = abs(pins[i]['x'] - pins[j]['x'])
            dy = abs(pins[i]['y'] - pins[j]['y'])
            d = max(dx, dy) + 0.4142 * min(dx, dy)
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
            out.append((i, j, d))
    out.sort(key=lambda t: t[2])
    return out


def octile(ax, ay, bx, by):
    dx = abs(ax - bx)
    dy = abs(ay - by)
    return (max(dx, dy) + 0.41421356 * min(dx, dy))


def seg_clear(ok, x1, y1, x2, y2):
    L = math.hypot(x2 - x1, y2 - y1)
    n = max(1, int(math.ceil(L / (STEP * 0.5))))
    for k in range(n + 1):
        t = k / n
        ix = int(round((x1 + t * (x2 - x1)) / STEP))
        iy = int(round((y1 + t * (y2 - y1)) / STEP))
        if ix < 0 or ix >= NX or iy < 0 or iy >= NY or not ok[iy, ix]:
            return False
    return True


def seg_list(pts):
    return [(pts[k][0], pts[k][1], pts[k + 1][0], pts[k + 1][1])
            for k in range(len(pts) - 1)
            if abs(pts[k][0] - pts[k + 1][0]) > 1e-6 or abs(pts[k][1] - pts[k + 1][1]) > 1e-6]


def simple_candidates(sx, sy, gx, gy):
    """0/1/2-bend horizontal / vertical / 45-degree candidate vertex lists."""
    dx, dy = gx - sx, gy - sy
    adx, ady = abs(dx), abs(dy)
    ux = 0 if abs(dx) < 1e-9 else (1 if dx > 0 else -1)
    uy = 0 if abs(dy) < 1e-9 else (1 if dy > 0 else -1)
    cands = []
    if adx < 1e-9 or ady < 1e-9 or abs(adx - ady) < 1e-9:
        cands.append([(sx, sy), (gx, gy)])
    if adx > 1e-9 and ady > 1e-9:
        if ux and uy:
            if adx <= ady + 1e-9:
                cands.append([(sx, sy), (gx, sy + uy * adx), (gx, gy)])
            if ady <= adx + 1e-9:
                cands.append([(sx, sy), (sx + ux * ady, gy), (gx, gy)])
            k = min(adx, ady) / 2.0
            if adx > ady:
                cands.append([(sx, sy), (sx + ux * (adx - k), sy),
                              (gx, sy + uy * k), (gx, gy)])
            else:
                cands.append([(sx, sy), (sx, sy + uy * (ady - k)),
                              (sx + ux * k, gy), (gx, gy)])
    out = []
    seen = set()
    for c in cands:
        key = tuple((round(x, 3), round(y, 3)) for x, y in c)
        if key in seen:
            continue
        seen.add(key)
        good = True
        for k in range(len(c) - 1):
            ddx = abs(c[k + 1][0] - c[k][0])
            ddy = abs(c[k + 1][1] - c[k][1])
            if not (ddx < 1e-6 or ddy < 1e-6 or abs(ddx - ddy) < 1e-3):
                good = False
                break
        if good:
            out.append(c)
    return out


def build_ok(m, nid):
    """Per-layer track ok mask + per-net global via ok mask."""
    ok = np.empty((NL, NY, NX), dtype=bool)
    for li in range(NL):
        own_pad = (m['pad_net'][li] == nid) & (~m['pad_multi'][li])
        a = (~m['pad_block'][li]) | own_pad
        a &= (~m['trk'][li]) | (m['trk_net'][li] == nid)
        # never route a track across a via of another net (vias exist on all layers)
        a &= (~m['via']) | (m['via_net'] == nid)
        a &= ~m['edge']
        ok[li] = a
    vok = ~m['via_edge']
    for li in range(NL):
        vok &= (~m['via_pad_block'][li]) | ((m['via_pad_net'][li] == nid) & (~m['via_pad13_block'][li]))
        vok &= (~m['via_trk'][li]) | (m['via_trk_net'][li] == nid)
    vok &= ~m['via']
    return ok, vok


def astar3d(m, nid, ok, vok, starts, goal_xy, goal_layers, max_expand=MAX_EXPAND):
    gix = int(round(goal_xy[0] / STEP))
    giy = int(round(goal_xy[1] / STEP))
    if not (0 <= gix < NX and 0 <= giy < NY):
        return None
    gidx = giy * NX + gix
    INF = float('inf')
    g = {}
    par = {}
    pq = []
    for (li, six, siy) in starts:
        si = siy * NX + six
        if not ok[li, siy, six]:
            continue
        hh = octile(six, siy, gix, giy) * STEP * ASTAR_W
        key = (li, si, 8)
        g[key] = 0.0
        par[key] = None
        heapq.heappush(pq, (hh, 0.0, li, si, 8))
    if not pq:
        return None
    exp = 0
    best = None
    while pq:
        f, gc, li, idx, pdir = heapq.heappop(pq)
        if g.get((li, idx, pdir), INF) < gc:
            continue
        exp += 1
        if exp > max_expand:
            return None
        iy, ix = divmod(idx, NX)
        if idx == gidx and li in goal_layers:
            best = (li, idx, pdir)
            break
        for di, ((dx, dy), dc) in enumerate(zip(DIRS, DCOST)):
            if pdir != 8 and di not in ALLOWED[pdir]:
                continue
            nx, ny = ix + dx, iy + dy
            if nx < 0 or nx >= NX or ny < 0 or ny >= NY:
                continue
            if not ok[li, ny, nx]:
                continue
            ng = gc + dc * float(m['pen'][ny, nx])
            if pdir != 8 and pdir != di:
                ng += BEND_COST
            key = (li, ny * NX + nx, di)
            if ng < g.get(key, INF):
                g[key] = ng
                par[key] = (li, idx, pdir)
                hh = octile(nx, ny, gix, giy) * STEP * ASTAR_W
                heapq.heappush(pq, (ng + hh, ng, li, ny * NX + nx, di))
        if m['th_net'][li, iy, ix] == nid:
            for lj in range(NL):
                if lj == li or not ok[lj, iy, ix]:
                    continue
                ng = gc + PAD_LAYER_COST
                key = (lj, idx, 8)
                if ng < g.get(key, INF):
                    g[key] = ng
                    par[key] = (li, idx, pdir)
                    hh = octile(ix, iy, gix, giy) * STEP * ASTAR_W
                    heapq.heappush(pq, (ng + hh, ng, lj, idx, 8))
        elif vok[iy, ix]:
            for lj in range(NL):
                if lj == li or not ok[lj, iy, ix]:
                    continue
                ng = gc + VIA_COST
                key = (lj, idx, 8)
                if ng < g.get(key, INF):
                    g[key] = ng
                    par[key] = (li, idx, pdir)
                    hh = octile(ix, iy, gix, giy) * STEP * ASTAR_W
                    heapq.heappush(pq, (ng + hh, ng, lj, idx, 8))
    if best is None:
        return None
    chain = []
    cur = best
    while cur is not None:
        chain.append(cur)
        cur = par.get(cur)
    chain.reverse()
    runs = []
    cur_layer = chain[0][0]
    run = []
    vias = []
    for (li, idx, pdir) in chain:
        iy, ix = divmod(idx, NX)
        if li != cur_layer:
            if run:
                runs.append((cur_layer, run))
            x, y = ix * STEP, iy * STEP
            if m['th_net'][cur_layer, iy, ix] != nid:
                vias.append((x, y))
            cur_layer = li
            run = [(ix, iy)]
        else:
            run.append((ix, iy))
    if run:
        runs.append((cur_layer, run))
    return runs, vias


def astar3d_nodir(m, nid, ok, vok, starts, goal_xy, goal_layers, max_expand=1_800_000):
    """Plain 3D A* (no direction state) used only as a connectivity fallback."""
    gix = int(round(goal_xy[0] / STEP))
    giy = int(round(goal_xy[1] / STEP))
    if not (0 <= gix < NX and 0 <= giy < NY):
        return None
    gidx = giy * NX + gix
    INF = float('inf')
    g = {}
    par = {}
    pq = []
    for (li, six, siy) in starts:
        si = siy * NX + six
        if not ok[li, siy, six]:
            continue
        hh = octile(six, siy, gix, giy) * STEP
        g[(li, si)] = 0.0
        par[(li, si)] = None
        heapq.heappush(pq, (hh, 0.0, li, si))
    if not pq:
        return None
    exp = 0
    best = None
    while pq:
        f, gc, li, idx = heapq.heappop(pq)
        if g.get((li, idx), INF) < gc:
            continue
        exp += 1
        if exp > max_expand:
            return None
        iy, ix = divmod(idx, NX)
        if idx == gidx and li in goal_layers:
            best = (li, idx)
            break
        for di, ((dx, dy), dc) in enumerate(zip(DIRS, DCOST)):
            nx, ny = ix + dx, iy + dy
            if nx < 0 or nx >= NX or ny < 0 or ny >= NY:
                continue
            if not ok[li, ny, nx]:
                continue
            ng = gc + dc * float(m['pen'][ny, nx])
            key = (li, ny * NX + nx)
            if ng < g.get(key, INF):
                g[key] = ng
                par[key] = (li, idx)
                hh = octile(nx, ny, gix, giy) * STEP
                heapq.heappush(pq, (ng + hh, ng, li, ny * NX + nx))
        if m['th_net'][li, iy, ix] == nid:
            for lj in range(NL):
                if lj == li or not ok[lj, iy, ix]:
                    continue
                ng = gc + PAD_LAYER_COST
                key = (lj, idx)
                if ng < g.get(key, INF):
                    g[key] = ng
                    par[key] = (li, idx)
                    hh = octile(ix, iy, gix, giy) * STEP
                    heapq.heappush(pq, (ng + hh, ng, lj, idx))
        elif vok[iy, ix]:
            for lj in range(NL):
                if lj == li or not ok[lj, iy, ix]:
                    continue
                ng = gc + VIA_COST
                key = (lj, idx)
                if ng < g.get(key, INF):
                    g[key] = ng
                    par[key] = (li, idx)
                    hh = octile(ix, iy, gix, giy) * STEP
                    heapq.heappush(pq, (ng + hh, ng, lj, idx))
    if best is None:
        return None
    chain = []
    cur = best
    while cur is not None:
        chain.append(cur)
        cur = par.get(cur)
    chain.reverse()
    runs = []
    cur_layer = chain[0][0]
    run = []
    vias = []
    for (li, idx) in chain:
        iy, ix = divmod(idx, NX)
        if li != cur_layer:
            if run:
                runs.append((cur_layer, run))
            x, y = ix * STEP, iy * STEP
            if m['th_net'][cur_layer, iy, ix] != nid:
                vias.append((x, y))
            cur_layer = li
            run = [(ix, iy)]
        else:
            run.append((ix, iy))
    if run:
        runs.append((cur_layer, run))
    return runs, vias


def clear_line(ok, x1, y1, x2, y2):
    L = math.hypot(x2 - x1, y2 - y1)
    n = max(1, int(math.ceil(L / (STEP * 0.5))))
    for k in range(n + 1):
        t = k / n
        ix = int(round((x1 + t * (x2 - x1)) / STEP))
        iy = int(round((y1 + t * (y2 - y1)) / STEP))
        if ix < 0 or ix >= NX or iy < 0 or iy >= NY or not ok[iy, ix]:
            return False
    return True


def simplify(run):
    if not run:
        return []
    out = [run[0]]
    for k in range(1, len(run) - 1):
        x0, y0 = out[-1]
        x1, y1 = run[k]
        x2, y2 = run[k + 1]
        d1 = (x1 - x0, y1 - y0)
        d2 = (x2 - x1, y2 - y1)
        if d1[0] * d2[1] - d1[1] * d2[0] == 0 and d1[0] * d2[0] + d1[1] * d2[1] > 0:
            continue
        out.append(run[k])
    out.append(run[-1])
    res = []
    for p in out:
        if not res or res[-1] != p:
            res.append(p)
    return res


def seg_dir(x1, y1, x2, y2):
    import math as _m
    return _m.atan2(y2 - y1, x2 - x1)


def angle_ok(a, b):
    import math as _m
    d = abs((a - b + _m.pi) % (2 * _m.pi) - _m.pi)
    return d <= _m.pi / 4 + 1e-6


def has_sharp_turn(pts):
    for k in range(1, len(pts) - 1):
        a = seg_dir(pts[k-1][0], pts[k-1][1], pts[k][0], pts[k][1])
        b = seg_dir(pts[k][0], pts[k][1], pts[k+1][0], pts[k+1][1])
        if not angle_ok(a, b):
            return True
    return False


def straighten(ok, pts):
    """Greedy farthest-reachable H/V/45 shortcut; no turn sharper than 45 deg."""
    if len(pts) <= 2:
        return pts
    out = [pts[0]]
    last_dir = None
    i = 0
    while i < len(pts) - 1:
        j = len(pts) - 1
        chosen = None
        while j > i:
            x1, y1 = pts[i]
            x2, y2 = pts[j]
            dx = abs(x2 - x1)
            dy = abs(y2 - y1)
            d = seg_dir(x1, y1, x2, y2)
            if (dx < 1e-6 or dy < 1e-6 or abs(dx - dy) < 1e-3) and                (last_dir is None or angle_ok(last_dir, d)) and                clear_line(ok, x1, y1, x2, y2):
                chosen = j
                break
            j -= 1
        if chosen is None:
            chosen = i + 1
        out.append(pts[chosen])
        last_dir = seg_dir(out[-2][0], out[-2][1], out[-1][0], out[-1][1])
        i = chosen
    return out


def route_edge(model, m, nid, pa, pb, log):
    sx, sy = pa['x'], pa['y']
    gx, gy = pb['x'], pb['y']
    six = int(round(sx / STEP)); siy = int(round(sy / STEP))
    gix = int(round(gx / STEP)); giy = int(round(gy / STEP))
    # route endpoints are grid points inside the pad copper (no off-angle stubs)
    sxg, syg = six * STEP, siy * STEP
    gxg, gyg = gix * STEP, giy * STEP
    # start layers
    if pa['layer'] == 12:
        start_layers = list(range(NL))
    elif pa['layer'] == 1:
        start_layers = [LIDX[1]]
    else:
        start_layers = [LIDX[2]]
    if pb['layer'] == 12:
        goal_layers = set(range(NL))
    elif pb['layer'] == 1:
        goal_layers = {LIDX[1]}
    else:
        goal_layers = {LIDX[2]}
    starts = [(li, six, siy) for li in start_layers if 0 <= six < NX and 0 <= siy < NY]
    ok, vok = build_ok(m, nid)
    t0 = time.time()

    # 1) clean simple paths first (0..2 bends, no via)
    layers_try = sorted(set(start_layers) & set(goal_layers))
    best = None
    for li in layers_try:
        for pts in simple_candidates(sxg, syg, gxg, gyg):
            segs0 = seg_list(pts)
            if all(seg_clear(ok[li], *s) for s in segs0):
                length0 = sum(math.hypot(x2 - x1, y2 - y1) for x1, y1, x2, y2 in segs0)
                bends0 = max(0, len(segs0) - 1)
                sc = length0 + 200.0 * bends0
                if best is None or sc < best[0]:
                    best = (sc, li, segs0, length0, bends0)
    if best is not None:
        _, li, segs0, length0, bends0 = best
        for (x1, y1, x2, y2) in segs0:
            raster_seg(m['trk'][li], m['trk_net'][li], x1, y1, x2, y2, TRACK_INFLATE, nid)
            raster_seg(m['via_trk'][li], m['via_trk_net'][li], x1, y1, x2, y2, VIA_TRK_INFLATE, nid)
        log(f'    simple {bends0}b L{LAYERS[li]} {length0:.0f}mil ({time.time()-t0:.2f}s)')
        return [(li, x1, y1, x2, y2) for (x1, y1, x2, y2) in segs0], [], length0

    # 2) maze fallback with vias
    res = astar3d(m, nid, ok, vok, starts, (gx, gy), goal_layers,
                   max_expand=ROUTE_LIMIT or MAX_EXPAND)
    if res is None:
        dbg_s = [(LAYERS[l], bool(ok[l, siy, six])) for l in start_layers]
        dbg_g = [(LAYERS[l], bool(ok[l, giy, gix])) for l in goal_layers]
        log(f'    no path ({time.time()-t0:.1f}s) start_ok={dbg_s} goal_ok={dbg_g} vok={bool(vok[siy,six])}')
        if os.environ.get('DEBUG_SEAL'):
            for lbl, (px, py) in (('start', (sx, sy)), ('goal', (gx, gy))):
                ix0 = int(round(px / STEP)); iy0 = int(round(py / STEP))
                occ = {}
                for dyy in range(-3, 4):
                    for dxx in range(-3, 4):
                        xx, yy = ix0 + dxx, iy0 + dyy
                        if not (0 <= xx < NX and 0 <= yy < NY):
                            continue
                        for li in range(NL):
                            k = m['trk_net'][li, yy, xx]
                            if m['trk'][li, yy, xx] and k != nid:
                                occ.setdefault('T:' + model.net_names[k], set()).add(LAYERS[li])
                            k = m['pad_net'][li, yy, xx]
                            if m['pad_block'][li, yy, xx] and k != nid:
                                occ.setdefault('P:' + model.net_names[k], set()).add(LAYERS[li])
                log('      seal %s %s' % (lbl, json.dumps({k: sorted(v) for k, v in occ.items()})[:900]))
        return None
    runs, vias = res
    # straighten each run
    out_runs = []
    total_bends = 0
    for (li, run) in runs:
        raw = simplify(run)
        raw_pts = [(ix * STEP, iy * STEP) for ix, iy in raw]
        if os.environ.get('DEBUG_RAW'):
            print('RAW L%d' % LAYERS[li], raw_pts, flush=True)
        pts2 = straighten(ok[li], raw_pts)
        if has_sharp_turn(pts2):
            pts2 = raw_pts
        out_runs.append((li, pts2))
    # build segments, drop duplicates
    segs = []
    for (li, pts) in out_runs:
        clean = []
        for p in pts:
            if not clean or (abs(clean[-1][0]-p[0]) > 1e-6 or abs(clean[-1][1]-p[1]) > 1e-6):
                clean.append(p)
        for k in range(len(clean) - 1):
            x1, y1 = clean[k]
            x2, y2 = clean[k + 1]
            if math.hypot(x2 - x1, y2 - y1) < 1e-6:
                continue
            segs.append((li, x1, y1, x2, y2))
        total_bends += max(0, len(clean) - 2 + 1)  # approximate
    # mark copper
    for (li, x1, y1, x2, y2) in segs:
        raster_seg(m['trk'][li], m['trk_net'][li], x1, y1, x2, y2, TRACK_INFLATE, nid)
        raster_seg(m['via_trk'][li], m['via_trk_net'][li], x1, y1, x2, y2, VIA_TRK_INFLATE, nid)
    for (x, y) in vias:
        mark_via(m, x, y, nid)
    length = sum(math.hypot(x2 - x1, y2 - y1) for (_, x1, y1, x2, y2) in segs)
    log(f'    OK {len(segs)} segs {len(vias)} vias {length:.0f}mil ({time.time()-t0:.1f}s)')
    return segs, vias, length


def net_span(pins):
    xs = [p['x'] for p in pins]
    ys = [p['y'] for p in pins]
    return math.hypot(max(xs) - min(xs), max(ys) - min(ys))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default='.work_b04r_route_20261202/b1_dump.json')
    ap.add_argument('--out', default='.work_b04r_route_20261202/plan_v12.json')
    ap.add_argument('--report', default='.work_b04r_route_20261202/plan_v12_report.json')
    ap.add_argument('--order', default='ledfirst')
    ap.add_argument('--limit', type=int, default=0)
    ap.add_argument('--bend', type=float, default=0.0)
    ap.add_argument('--w', type=float, default=0.0)
    ap.add_argument('--pen-k', type=float, default=0.0)
    args = ap.parse_args()
    global BEND_COST, ASTAR_W, PEN_K
    if args.bend: BEND_COST = args.bend
    if args.w: ASTAR_W = args.w
    if args.pen_k: PEN_K = args.pen_k

    t0 = time.time()
    model = Model(args.model)
    log = lambda s: print(s, flush=True)
    m = build_masks(model)
    log(f'[grid] {NX}x{NY} x{NL} build {time.time()-t0:.1f}s')

    POWER = {'GND', '+5V', '+VLED'}
    routable = []
    skipped = {}
    for n, pins in model.nets.items():
        if n in POWER:
            skipped[n] = 'power-pour'
            continue
        if n == '' or n.startswith('UNCONNECTED-'):
            skipped[n] = 'no-net'
            continue
        if len(pins) < 2:
            skipped[n] = 'single-pad'
            continue
        routable.append(n)

    # Collect every MST edge as an independent task.
    # SMD-touching fanout edges go first; then TH<->TH edges, long first.
    tasks = []
    for n in routable:
        pins = model.nets[n]
        for idx, (a, b, d) in enumerate(mst_edges(pins)):
            pa, pb = pins[a], pins[b]
            smd = pa['layer'] in (1, 2) or pb['layer'] in (1, 2)
            if not smd:
                # TH<->TH last, long first (they are few and flexible)
                prio, key = 2, -d
            elif model.cls(n) == 'LED':
                # LED nets: lowest priority (user allows leaving them), short first
                prio, key = 1, d
            else:
                # logic nets first, longest first (they must cross the board)
                prio, key = 0, -d
            tasks.append(dict(prio=prio, key=key,
                              net=n, idx=idx, pa=pa, pb=pb, d=d))
    tasks.sort(key=lambda t: (t['prio'], t['key'], t['net'], t['idx']))
    if args.limit:
        tasks = tasks[:args.limit]
    log(f'[order] nets={len(routable)} edges={len(tasks)} '
        f'smd={sum(1 for t in tasks if t["prio"]==0)}')

    results = {n: dict(segs=[], vias=[], failed=False,
                       pins=len(model.nets[n]), cls=model.cls(n)) for n in routable}

    for ti, t in enumerate(tasks):
        n = t['net']; nid = model.net_id[n]
        pa, pb = t['pa'], t['pb']
        kind = 'SMD' if t['prio'] == 0 else 'TH'
        log(f'[{ti+1}/{len(tasks)}] {kind} {n}  {pa["des"]}.{pa["pad"]}->{pb["des"]}.{pb["pad"]} d={t["d"]:.0f}')
        res = route_edge(model, m, nid, pa, pb, log)
        r = results[n]
        if res is None:
            r['failed'] = True
            log(f'    FAILED {pa["des"]}.{pa["pad"]} -> {pb["des"]}.{pb["pad"]}')
        else:
            segs, vias, length = res
            r['segs'].extend(segs)
            for v in vias:
                if v not in r['vias']:
                    r['vias'].append(v)
        if (ti + 1) % 20 == 0:
            log(f'  -- progress {ti+1}/{len(tasks)} elapsed={time.time()-t0:.0f}s')

    plan = []
    report = {'nets': {}, 'failed': {}, 'skipped': skipped}
    for n in routable:
        r = results[n]
        if r['failed']:
            report['failed'][n] = 'no path'
            plan.append(dict(net=n, width=TRACK_W, lines=[], vias=[], failed=True))
        else:
            lines = [dict(Layer=li, X1=round(x1, 3), Y1=round(y1, 3),
                          X2=round(x2, 3), Y2=round(y2, 3))
                     for (li, x1, y1, x2, y2) in r['segs']]
            plan.append(dict(net=n, width=TRACK_W, lines=lines,
                             vias=[[round(x, 3), round(y, 3)] for x, y in r['vias']],
                             failed=False))
            report['nets'][n] = dict(cls=r['cls'], pins=r['pins'], segs=len(lines),
                                     vias=len(r['vias']),
                                     length=sum(math.hypot(s['X2']-s['X1'], s['Y2']-s['Y1']) for s in lines),
                                     layers=sorted({s['Layer'] for s in lines}))

    report['summary'] = dict(routed=len(report['nets']), failed=len(report['failed']),
                             lines=sum(len(p['lines']) for p in plan),
                             vias=sum(len(p['vias']) for p in plan),
                             elapsed=round(time.time()-t0, 1))
    json.dump(plan, open(args.out, 'w', encoding='utf-8'), ensure_ascii=False)
    json.dump(report, open(args.report, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log(f'[done] routed={len(report["nets"])} failed={len(report["failed"])} '
        f'lines={report["summary"]["lines"]} vias={report["summary"]["vias"]} time={time.time()-t0:.0f}s')
    for n in report['failed']:
        log('  FAILED: ' + n)


if __name__ == '__main__':
    main()
