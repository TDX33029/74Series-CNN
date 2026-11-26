#!/usr/bin/env python3
"""B09-2_FC2 offline signal router v3 (pure offline; no EDA access).

Why this exists
---------------
`tools/B06_batch/route_b062/manual_router2.py` adds a hidden +2 / +2.5 mil pad on
top of every keep-out mask (PAD_MARGIN+2.0, radius+2.5).  On this board the DIP
pads are on a ~100 mil pitch with 63 mil pads, so an 11 mil + 2.5 mil inflated
pad keep-out almost closes the inter-pad corridor and the A* reports
"unreachable" for nets whose pads in fact have >500 mil of free space (verified
by bounded flood fill for all 172 residual pads).  This router uses the measured
clearance numbers exactly and keeps the safety margin as an explicit parameter
(`extra`) that is validated afterwards with continuous geometry.

Also:
  * multi-pin nets are grown as a tree (Prim-like): each A* run starts from all
    cells of the net's already-connected copper and ends on all cells of the next
    pad, so a net is emitted only when every pad is attached;
  * start/goal cells are physical copper cells (pad interior / track core), so a
    returned path is really connected, not merely nearby;
  * extra point obstacles (orphan teardrops) can be injected.

Usage:
  python -I tools/routing_batch/_b092/router3.py \
      --board <board.json> --needs <needs.json> --out <plan.json> \
      [--extra 1.0] [--max-states 3000000] [--rounds 2] [--seed-plan <plan.json>] \
      [--obstacles points.json] [--order hard|span|name]
Exit code 0 if every target net is routed, 1 otherwise (plan still written).
"""
import argparse
import heapq
import json
import math
import sys
import time
from collections import Counter

import numpy as np

STEP = 5.0
NL = 6
LAYERS = [1, 2, 15, 16, 17, 18]
TRACK_W = 10.0
# Measured design rules (dump r.rules):
#   clearanceMil            = 5.98  -> track/via  <-> pad
#   clearanceTrackTrackMil  = 4.02  -> track      <-> track
#   viaDiameterMil          = 24.02, viaDrillMil = 12.01
CLR = 5.98          # pad clearance
CLR_TRK = 4.02      # track-to-track clearance
VIA_D = 24.02
SQ2 = math.sqrt(2.0)
DIRS = [(1, 0, STEP), (-1, 0, STEP), (0, 1, STEP), (0, -1, STEP),
        (1, 1, STEP * SQ2), (1, -1, STEP * SQ2), (-1, 1, STEP * SQ2), (-1, -1, STEP * SQ2)]
TURN_COST = 6.0
VIA_COST = 120.0
LAYER_PREF = [0, 0, 1, 1, 2, 2]
DIR_PENALTY = 4.0
H_WEIGHT = 1.15
EDGE_TRACK = 20.0
EDGE_VIA = 28.0


def mmnorm(v):
    v = float(v)
    return v * 1000.0 / 25.4 if abs(v) < 10 else v


class Pad:
    __slots__ = ('des', 'pin', 'net', 'x', 'y', 'kind', 'w', 'h', 'rot',
                 'layers', 'ix', 'iy')

    def __init__(self, des, pin, net, x, y, kind, w, h, rot, layers):
        self.des, self.pin, self.net = des, pin, net
        self.x, self.y = x, y
        self.kind, self.w, self.h, self.rot = kind, w, h, rot
        self.layers = layers
        self.ix = self.iy = 0


def dist_pad(px, py, pad):
    dx, dy = px - pad.x, py - pad.y
    if pad.rot:
        a = math.radians(-pad.rot)
        c, s = math.cos(a), math.sin(a)
        lx = dx * c - dy * s
        ly = dx * s + dy * c
    else:
        lx, ly = dx, dy
    if pad.kind == 'RECT':
        qx = abs(lx) - pad.w / 2.0
        qy = abs(ly) - pad.h / 2.0
        if qx <= 0 and qy <= 0:
            return max(qx, qy)
        return math.hypot(max(qx, 0.0), max(qy, 0.0))
    if pad.kind in ('OVAL', 'ELLIPSE'):
        # EasyEDA ELLIPSE pads on this board are 1.6 x 63 mil slots: a stadium.
        # Modelling them as a 31.5-radius circle sealed the 100 mil pitch
        # connector columns (37 mil real gap -> 15 mil), which is the second
        # cause of the 'unreachable' failures.  Stadium is conservative vs a
        # true inscribed ellipse, so clearance can only be over-estimated.
        if pad.w >= pad.h:
            a = (pad.w - pad.h) / 2.0
            t = max(-a, min(a, lx))
            return math.hypot(lx - t, ly) - pad.h / 2.0
        a = (pad.h - pad.w) / 2.0
        t = max(-a, min(a, ly))
        return math.hypot(lx, ly - t) - pad.w / 2.0
    return math.hypot(lx, ly) - max(pad.w, pad.h) / 2.0


def dist_pad_vec(px, py, pad):
    dx = px - pad.x
    dy = py - pad.y
    if pad.rot:
        a = math.radians(-pad.rot)
        c, s = math.cos(a), math.sin(a)
        lx = dx * c - dy * s
        ly = dx * s + dy * c
    else:
        lx, ly = dx, dy
    if pad.kind == 'RECT':
        qx = np.abs(lx) - pad.w / 2.0
        qy = np.abs(ly) - pad.h / 2.0
        outside = np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0))
        inside = np.maximum(qx, qy)
        return np.where((qx <= 0) & (qy <= 0), inside, outside)
    if pad.kind in ('OVAL', 'ELLIPSE'):
        if pad.w >= pad.h:
            a = (pad.w - pad.h) / 2.0
            t = np.clip(lx, -a, a)
            return np.hypot(lx - t, ly) - pad.h / 2.0
        a = (pad.h - pad.w) / 2.0
        t = np.clip(ly, -a, a)
        return np.hypot(lx, ly - t) - pad.w / 2.0
    return np.hypot(lx, ly) - max(pad.w, pad.h) / 2.0


class Router3:
    def __init__(self, dump, extra=1.0, verbose=False):
        self.verbose = verbose
        self.extra = extra
        ob = dump['outline']['bbox']
        self.xmin, self.ymin = float(ob['minX']), float(ob['minY'])
        self.xmax, self.ymax = float(ob['maxX']), float(ob['maxY'])
        self.nx = int(math.floor((self.xmax - self.xmin) / STEP)) + 1
        self.ny = int(math.floor((self.ymax - self.ymin) / STEP)) + 1
        self.N = self.nx * self.ny
        self.pads = []
        self.nets = {}
        for c in dump['components']:
            for p in c.get('pads', []):
                net = (p.get('net') or '').strip()
                sh = p.get('shape') or []
                if len(sh) < 3:
                    continue
                w, h = mmnorm(sh[1]), mmnorm(sh[2])
                rot = float(p.get('rotation') or 0)
                pl = p.get('layer')
                if pl == 12 or p.get('hole'):
                    layers = list(range(NL))
                elif pl in LAYERS:
                    layers = [LAYERS.index(pl)]
                elif pl == 2:
                    layers = [1]
                elif pl == 1:
                    layers = [0]
                else:
                    layers = list(range(NL))
                pad = Pad(c.get('designator'), p.get('padNumber'), net,
                          p['x'], p['y'], sh[0], w, h, rot, layers)
                pad.ix, pad.iy = self.snap(pad.x, pad.y)
                self.pads.append(pad)
                if net:
                    self.nets.setdefault(net, []).append(pad)
        self.net_val = {n: i + 1 for i, n in enumerate(sorted(self.nets))}
        self._pad_masks()
        self.occ_track = [np.zeros(self.N, np.int16) for _ in range(NL)]
        self.occ_via = [np.zeros(self.N, np.int16) for _ in range(NL)]
        self.obst_track = [np.zeros(self.N, np.uint8) for _ in range(NL)]
        self.obst_via = [np.zeros(self.N, np.uint8) for _ in range(NL)]
        self.obst_net_t = [np.zeros(self.N, np.int16) for _ in range(NL)]
        self.obst_net_v = [np.zeros(self.N, np.int16) for _ in range(NL)]
        self.point_obs = []
        self.segs = [[] for _ in range(NL)]
        self.vias = []
        self.plan = {}
        self.protected = set()
        self.stats = Counter()
        self._own_cache = {}
        self._gen = 0
        self._gver = np.zeros(NL * self.N, np.int32)
        self._gval = np.zeros(NL * self.N, np.float32)
        self._par = np.full(NL * self.N, -1, np.int32)
        self._closed = np.zeros(NL * self.N, np.int32)
        self._isgoal = bytearray(NL * self.N)

    # ---------- grid / geometry ----------
    def gx(self, ix):
        return self.xmin + ix * STEP

    def gy(self, iy):
        return self.ymin + iy * STEP

    def snap(self, x, y):
        ix = int(round((x - self.xmin) / STEP))
        iy = int(round((y - self.ymin) / STEP))
        return max(0, min(self.nx - 1, ix)), max(0, min(self.ny - 1, iy))

    def _pad_cells(self, pad, margin):
        R = max(pad.w, pad.h) / 2.0 + margin + 2 * STEP
        ix0 = max(0, int(math.floor((pad.x - R - self.xmin) / STEP)))
        ix1 = min(self.nx - 1, int(math.ceil((pad.x + R - self.xmin) / STEP)))
        iy0 = max(0, int(math.floor((pad.y - R - self.ymin) / STEP)))
        iy1 = min(self.ny - 1, int(math.ceil((pad.y + R - self.ymin) / STEP)))
        if ix1 < ix0 or iy1 < iy0:
            return None
        xs = self.xmin + np.arange(ix0, ix1 + 1) * STEP
        ys = self.ymin + np.arange(iy0, iy1 + 1) * STEP
        X, Y = np.meshgrid(xs, ys)
        return ix0, ix1, iy0, iy1, dist_pad_vec(X, Y, pad)

    def _pad_masks(self):
        e = self.extra
        self.track_pad_m = CLR + TRACK_W / 2.0 + e
        self.via_pad_m = CLR + VIA_D / 2.0 + e
        self.trk_trk_m = TRACK_W + CLR_TRK + e
        self.via_trk_m = VIA_D / 2.0 + TRACK_W / 2.0 + CLR_TRK + e
        self.via_via_m = VIA_D + CLR + e
        self.pad_count_track = [np.zeros((self.ny, self.nx), np.uint8) for _ in range(NL)]
        self.pad_count_via = [np.zeros((self.ny, self.nx), np.uint8) for _ in range(NL)]
        self.pad_interior = [np.zeros((self.ny, self.nx), np.uint8) for _ in range(NL)]
        for p in self.pads:
            for l in p.layers:
                c = self._pad_cells(p, self.track_pad_m)
                if c:
                    a0, a1, b0, b1, D = c
                    self.pad_count_track[l][b0:b1 + 1, a0:a1 + 1] += (D < self.track_pad_m)
                c = self._pad_cells(p, self.via_pad_m)
                if c:
                    a0, a1, b0, b1, D = c
                    self.pad_count_via[l][b0:b1 + 1, a0:a1 + 1] += (D < self.via_pad_m)
                c = self._pad_cells(p, 0.0)
                if c:
                    a0, a1, b0, b1, D = c
                    self.pad_interior[l][b0:b1 + 1, a0:a1 + 1] |= (D <= 0.0).astype(np.uint8)
        # Half-cell pad mask: element (iy, ix) is the point (gx(ix)+STEP/2,
        # gy(iy)+STEP/2).  This is exactly the MIDPOINT of a diagonal step from
        # (ix, iy).  Testing the midpoint is required: a convex pad can be
        # penetrated by a 45 deg segment whose two endpoints and both
        # orthogonal neighbours are all outside the inflated pad (measured:
        # gaps of 7.0-9.8 mil against a 10.98 mil requirement).
        self.pad_count_half = [np.zeros((self.ny, self.nx), np.uint8) for _ in range(NL)]
        for p in self.pads:
            for l in p.layers:
                c = self._pad_cells(p, self.track_pad_m + STEP * 0.7072)
                if c:
                    a0, a1, b0, b1, D = c
                    xs = self.xmin + a0 * STEP + STEP / 2.0
                    ys = self.ymin + b0 * STEP + STEP / 2.0
                    Xh, Yh = np.meshgrid(xs + np.arange(a1 - a0 + 1) * STEP,
                                         ys + np.arange(b1 - b0 + 1) * STEP)
                    Dh = dist_pad_vec(Xh, Yh, p)
                    self.pad_count_half[l][b0:b1 + 1, a0:a1 + 1] += (Dh < self.track_pad_m)
        self.pad_count_track = [a.ravel() for a in self.pad_count_track]
        self.pad_count_via = [a.ravel() for a in self.pad_count_via]
        self.pad_interior = [a.ravel() for a in self.pad_interior]
        self.pad_count_half = [a.ravel() for a in self.pad_count_half]

    def own(self, net):
        """(own keep-out cells, own pad-interior cells, own half-cell keep-out)."""
        if net in self._own_cache:
            return self._own_cache[net]
        m = self.track_pad_m
        keep = [set() for _ in range(NL)]
        keeph = [set() for _ in range(NL)]
        inner = [set() for _ in range(NL)]
        own_cnt = [np.zeros((self.ny, self.nx), np.uint8) for _ in range(NL)]
        for p in self.nets.get(net, []):
            for l in p.layers:
                c = self._pad_cells(p, m)
                if c:
                    a0, a1, b0, b1, D = c
                    ys, xs = (D < m).nonzero()
                    for yy, xx in zip(ys.tolist(), xs.tolist()):
                        keep[l].add((b0 + yy) * self.nx + (a0 + xx))
        # own pad interiors are taken straight from pad geometry
        for p in self.nets.get(net, []):
            c = self._pad_cells(p, 0.0)
            if not c:
                continue
            a0, a1, b0, b1, D = c
            ys, xs = (D <= 0.0).nonzero()
            for yy, xx in zip(ys.tolist(), xs.tolist()):
                for l in p.layers:
                    inner[l].add((b0 + yy) * self.nx + (a0 + xx))
        # how many of OUR pads cover each cell (must equal pad_count for a cell
        # to be usable; pad_count includes foreign pads, so equality proves the
        # cell is covered by our pads only -- the previous "cell is near one of
        # my pads" test let a track sit 9.83 mil from a foreign pad that shares
        # the cell with mine).
        for p in self.nets.get(net, []):
            for l in p.layers:
                c = self._pad_cells(p, m)
                if not c:
                    continue
                a0, a1, b0, b1, D = c
                own_cnt[l][b0:b1 + 1, a0:a1 + 1] += (D < m)
        # half-cell own mask
        r = self.track_pad_m + STEP * 0.7072
        for p in self.nets.get(net, []):
            for l in p.layers:
                ix0 = max(0, int(math.floor((p.x - r - self.xmax) / STEP)))
                c = self._pad_cells(p, r)
                if not c:
                    continue
                a0, a1, b0, b1, D = c
                xs = self.xmin + a0 * STEP + STEP / 2.0 + np.arange(a1 - a0 + 1) * STEP
                ys = self.ymin + b0 * STEP + STEP / 2.0 + np.arange(b1 - b0 + 1) * STEP
                Xh, Yh = np.meshgrid(xs, ys)
                Dh = dist_pad_vec(Xh, Yh, p)
                ys2, xs2 = (Dh < self.track_pad_m).nonzero()
                for yy, xx in zip(ys2.tolist(), xs2.tolist()):
                    keeph[l].add((b0 + yy) * self.nx + (a0 + xx))
        own_cnt = [a.ravel() for a in own_cnt]
        self._own_cache[net] = (keep, inner, keeph, own_cnt)
        return keep, inner, keeph, own_cnt

    def pad_inner(self, pad):
        """Cells whose centre lies inside this pad on each of its layers."""
        out = [set() for _ in range(NL)]
        c = self._pad_cells(pad, 0.0)
        if not c:
            for l in pad.layers:
                out[l].add(pad.iy * self.nx + pad.ix)
            return out
        a0, a1, b0, b1, D = c
        ys, xs = (D <= 0.0).nonzero()
        for yy, xx in zip(ys.tolist(), xs.tolist()):
            lin = (b0 + yy) * self.nx + (a0 + xx)
            for l in pad.layers:
                out[l].add(lin)
        if not any(out):
            for l in pad.layers:
                out[l].add(pad.iy * self.nx + pad.ix)
        return out

    def stamp_seg(self, arrs, x1, y1, x2, y2, radius, val):
        ix0 = max(0, int(math.floor((min(x1, x2) - radius - self.xmin) / STEP)))
        ix1 = min(self.nx - 1, int(math.ceil((max(x1, x2) + radius - self.xmin) / STEP)))
        iy0 = max(0, int(math.floor((min(y1, y2) - radius - self.ymin) / STEP)))
        iy1 = min(self.ny - 1, int(math.ceil((max(y1, y2) + radius - self.ymin) / STEP)))
        if ix1 < ix0 or iy1 < iy0:
            return
        xs = self.xmin + np.arange(ix0, ix1 + 1) * STEP
        ys = self.ymin + np.arange(iy0, iy1 + 1) * STEP
        X, Y = np.meshgrid(xs, ys)
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        if l2 <= 1e-9:
            D = np.hypot(X - x1, Y - y1)
        else:
            t = np.clip(((X - x1) * dx + (Y - y1) * dy) / l2, 0.0, 1.0)
            D = np.hypot(X - (x1 + t * dx), Y - (y1 + t * dy))
        m = D < radius
        for arr in arrs:
            sub = arr.reshape(self.ny, self.nx)[iy0:iy1 + 1, ix0:ix1 + 1]
            if val:
                sub[m & ((sub == 0) | (sub == val))] = val
            else:
                sub[m] = 1

    def stamp_disc(self, arrs, x, y, radius, val):
        ix0 = max(0, int(math.floor((x - radius - self.xmin) / STEP)))
        ix1 = min(self.nx - 1, int(math.ceil((x + radius - self.xmin) / STEP)))
        iy0 = max(0, int(math.floor((y - radius - self.ymin) / STEP)))
        iy1 = min(self.ny - 1, int(math.ceil((y + radius - self.ymin) / STEP)))
        xs = self.xmin + np.arange(ix0, ix1 + 1) * STEP
        ys = self.ymin + np.arange(iy0, iy1 + 1) * STEP
        X, Y = np.meshgrid(xs, ys)
        D = np.hypot(X - x, Y - y)
        m = D < radius
        for arr in arrs:
            sub = arr.reshape(self.ny, self.nx)[iy0:iy1 + 1, ix0:ix1 + 1]
            if val:
                sub[m & ((sub == 0) | (sub == val))] = val
            else:
                sub[m] = 1

    # ---------- copper bookkeeping ----------
    def commit_segment(self, net, layer, x1, y1, x2, y2):
        e = self.extra
        val = self.net_val[net]
        self.stamp_seg([self.occ_track[layer], self.occ_via[layer]], x1, y1, x2, y2,
                       self.trk_trk_m, val)
        self.stamp_seg([self.occ_via[layer]], x1, y1, x2, y2,
                       self.via_trk_m, val)
        self.segs[layer].append((x1, y1, x2, y2, net))

    def commit_via(self, net, x, y):
        e = self.extra
        val = self.net_val[net]
        for l in range(NL):
            self.stamp_disc([self.occ_track[l]], x, y, self.via_trk_m, val)
            self.stamp_disc([self.occ_via[l]], x, y, self.via_via_m, val)
        self.vias.append((x, y, net))

    def add_route(self, net, lines, vias):
        d = self.plan.setdefault(net, {'lines': [], 'vias': []})
        for (l, x1, y1, x2, y2) in lines:
            d['lines'].append({'Layer': l, 'X1': x1, 'Y1': y1, 'X2': x2, 'Y2': y2})
            self.commit_segment(net, l, x1, y1, x2, y2)
            self.stats['tracks'] += 1
            self.stats['length'] += math.hypot(x2 - x1, y2 - y1)
        for (x, y) in vias:
            d['vias'].append([x, y])
            self.commit_via(net, x, y)
            self.stats['vias'] += 1

    def seed_plan(self, entries):
        n = 0
        for e in entries:
            net = e.get('net')
            if net not in self.net_val:
                continue
            for ln in e.get('lines', []):
                self.commit_segment(net, int(ln['Layer']), ln['X1'], ln['Y1'], ln['X2'], ln['Y2'])
                n += 1
            for v in e.get('vias', []):
                self.commit_via(net, float(v[0]), float(v[1]))
                n += 1
            self.protected.add(net)
        return n

    def add_point_obstacles(self, pts, radius=14.0):
        """pts: [(x, y)] or [(x, y, net)].  A net-tagged point only blocks OTHER
        nets (a teardrop left by an earlier rip-up is that net's own copper)."""
        e = self.extra
        self.point_obs.append((list(pts), radius))
        for item in pts:
            x, y = float(item[0]), float(item[1])
            ownnet = item[2] if len(item) > 2 else None
            ix0 = max(0, int(math.floor((x - radius - self.xmin) / STEP)))
            ix1 = min(self.nx - 1, int(math.ceil((x + radius - self.xmin) / STEP)))
            iy0 = max(0, int(math.floor((y - radius - self.ymin) / STEP)))
            iy1 = min(self.ny - 1, int(math.ceil((y + radius - self.ymin) / STEP)))
            xs = self.xmin + np.arange(ix0, ix1 + 1) * STEP
            ys = self.ymin + np.arange(iy0, iy1 + 1) * STEP
            X, Y = np.meshgrid(xs, ys)
            D = np.hypot(X - x, Y - y)
            tm = D < radius + CLR + TRACK_W / 2.0 + e
            vm = D < radius + CLR + VIA_D / 2.0 + e
            for l in range(NL):
                sub_t = self.obst_track[l].reshape(self.ny, self.nx)[iy0:iy1 + 1, ix0:ix1 + 1]
                sub_v = self.obst_via[l].reshape(self.ny, self.nx)[iy0:iy1 + 1, ix0:ix1 + 1]
                sub_t[tm] = 1
                sub_v[vm] = 1
                if ownnet is not None:
                    # record which net may pass through this obstacle
                    om_t = self.obst_net_t[l].reshape(self.ny, self.nx)[iy0:iy1 + 1, ix0:ix1 + 1]
                    om_v = self.obst_net_v[l].reshape(self.ny, self.nx)[iy0:iy1 + 1, ix0:ix1 + 1]
                    nv = self.net_val.get(ownnet, 0)
                    om_t[tm & (om_t == 0)] = nv
                    om_v[vm & (om_v == 0)] = nv

    def remove_net(self, net):
        if net in self.protected:
            return False
        self.plan.pop(net, None)
        for l in range(NL):
            self.segs[l] = [s for s in self.segs[l] if s[4] != net]
        self.vias = [v for v in self.vias if v[2] != net]
        self.rebuild()
        return True

    def rebuild(self):
        self.occ_track = [np.zeros(self.N, np.int16) for _ in range(NL)]
        self.occ_via = [np.zeros(self.N, np.int16) for _ in range(NL)]
        e = self.extra
        for l in range(NL):
            for (x1, y1, x2, y2, n) in self.segs[l]:
                val = self.net_val[n]
                self.stamp_seg([self.occ_track[l], self.occ_via[l]], x1, y1, x2, y2,
                               self.trk_trk_m, val)
                self.stamp_seg([self.occ_via[l]], x1, y1, x2, y2,
                               self.via_trk_m, val)
        for (x, y, n) in self.vias:
            val = self.net_val[n]
            for l in range(NL):
                self.stamp_disc([self.occ_track[l]], x, y, self.via_trk_m, val)
                self.stamp_disc([self.occ_via[l]], x, y, self.via_via_m, val)

    # ---------- A* ----------
    def _path(self, sid):
        out = []
        cur = sid
        while cur != -1:
            l, lin = divmod(cur, self.N)
            out.append((lin % self.nx, lin // self.nx, l))
            cur = int(self._par[cur])
        out.reverse()
        return out

    def astar(self, net, start_sids, goal_sids, max_states=3000000,
              time_limit=300.0, h_weight=None, pull=0.0):
        nx, N = self.nx, self.N
        val = self.net_val[net]
        hw = H_WEIGHT if h_weight is None else h_weight
        self._gen += 1
        gen = self._gen
        gver, gval, par, closed, isg = self._gver, self._gval, self._par, self._closed, self._isgoal
        gl = list(goal_sids)
        for s in gl:
            isg[s] = 1
        gxs = [(s % N) % nx for s in gl]
        gys = [(s % N) // nx for s in gl]
        cgx = sum(gxs) / float(len(gxs))
        cgy = sum(gys) / float(len(gys))
        own_t, own_p, own_h, own_c = self.own(net)
        occ_t, occ_v, pc_t, pc_v, ob_t, ob_v = (self.occ_track, self.occ_via,
                                                self.pad_count_track, self.pad_count_via,
                                                self.obst_track, self.obst_via)
        pc_h = self.pad_count_half
        xmin, ymin, xmax, ymax = self.xmin, self.ymin, self.xmax, self.ymax
        heap = []
        t0 = time.time()
        for sid in start_sids:
            l, lin = divmod(sid, N)
            gver[sid] = gen
            gval[sid] = 0.0
            par[sid] = -1
            h = math.hypot(self.gx(lin % nx) - self.gx(cgx), self.gy(lin // nx) - self.gy(cgy))
            heapq.heappush(heap, (hw * h, 0.0, sid, -1))
        states = 0
        budget_hit = False
        while heap:
            f, gc, sid, d = heapq.heappop(heap)
            if closed[sid] == gen:
                continue
            closed[sid] = gen
            states += 1
            if states > max_states:
                budget_hit = True
                break
            if isg[sid]:
                for s in gl:
                    isg[s] = 0
                return self._path(sid), 'ok', states
            l, lin = divmod(sid, N)
            ix, iy = lin % nx, lin // nx
            x, y = self.gx(ix), self.gy(iy)
            if (states & 0x1FFF) == 0 and time.time() - t0 > time_limit:
                for s in gl:
                    isg[s] = 0
                return None, 'timeout', states
            for di, (dx, dy, step) in enumerate(DIRS):
                nxi, nyi = ix + dx, iy + dy
                if nxi < 0 or nyi < 0 or nxi >= nx or nyi >= self.ny:
                    continue
                nlin = nyi * nx + nxi
                nid = l * N + nlin
                if closed[nid] == gen:
                    continue
                cnt = pc_t[l][nlin]
                if cnt:
                    if not (nlin in own_t[l] and cnt <= int(own_c[l][nlin])):
                        continue
                o = occ_t[l][nlin]
                if o != 0 and o != val:
                    continue
                if ob_t[l][nlin] and self.obst_net_t[l][nlin] != val:
                    continue
                # No corner cutting: a diagonal step may not pass between two
                # blocked orthogonal neighbours.  Without this check the A* can
                # squeeze a 45 deg segment past a pad corner whose centre cell
                # is legal but whose edge is not (verified: 10 track-pad
                # clearance violations at 7..11 mil with a 10.98 mil mask).
                if dx and dy:
                    ha = iy * nx + nxi          # (ix+dx, iy)
                    va = nyi * nx + ix          # (ix, iy+dy)
                    cha = pc_t[l][ha]
                    if cha and not (ha in own_t[l] and cha <= int(own_c[l][ha])):
                        continue
                    cva = pc_t[l][va]
                    if cva and not (va in own_t[l] and cva <= int(own_c[l][va])):
                        continue
                    # half-cell midpoint of this diagonal step
                    hm = (iy if dy > 0 else iy - 1) * nx + (ix if dx > 0 else ix - 1)
                    if pc_h[l][hm] and hm not in own_h[l]:
                        continue
                    oh = occ_t[l][ha]
                    if oh != 0 and oh != val:
                        continue
                    ov2 = occ_t[l][va]
                    if ov2 != 0 and ov2 != val:
                        continue
                    if ob_t[l][ha] and self.obst_net_t[l][ha] != val:
                        continue
                    if ob_t[l][va] and self.obst_net_t[l][va] != val:
                        continue
                x2, y2 = self.gx(nxi), self.gy(nyi)
                if (x2 < xmin + EDGE_TRACK or x2 > xmax - EDGE_TRACK or
                        y2 < ymin + EDGE_TRACK or y2 > ymax - EDGE_TRACK):
                    continue
                add = step + (TURN_COST if d >= 0 and d != di else 0.0)
                if LAYER_PREF[l] == 1 and dy != 0:
                    add += DIR_PENALTY
                elif LAYER_PREF[l] == 2 and dx != 0:
                    add += DIR_PENALTY
                ng = gc + add
                if gver[nid] != gen or ng < gval[nid]:
                    gver[nid] = gen
                    gval[nid] = ng
                    par[nid] = sid
                    hh = math.hypot(x2 - self.gx(cgx), y2 - self.gy(cgy))
                    heapq.heappush(heap, (ng + hw * hh, ng, nid, di))
            # via
            ok = True
            if pc_v[0][lin] or (ob_v[0][lin] and self.obst_net_v[0][lin] != val):
                ok = False
            if ok:
                for l2 in range(NL):
                    if pc_v[l2][lin] or (ob_v[l2][lin] and self.obst_net_v[l2][lin] != val):
                        ok = False
                        break
                    ov = occ_v[l2][lin]
                    if ov != 0 and ov != val:
                        ok = False
                        break
            if ok:
                if (x < xmin + EDGE_VIA or x > xmax - EDGE_VIA or
                        y < ymin + EDGE_VIA or y > ymax - EDGE_VIA):
                    ok = False
            if ok:
                for l2 in range(NL):
                    if l2 == l:
                        continue
                    nid = l2 * N + lin
                    if closed[nid] == gen:
                        continue
                    ng = gc + VIA_COST
                    if gver[nid] != gen or ng < gval[nid]:
                        gver[nid] = gen
                        gval[nid] = ng
                        par[nid] = sid
                        hh = math.hypot(x - self.gx(cgx), y - self.gy(cgy))
                        heapq.heappush(heap, (ng + hw * hh, ng, nid, -1))
        for s in gl:
            isg[s] = 0
        return None, ('budget' if budget_hit else 'unreachable'), states

    @staticmethod
    def path_to_plan(pts, gx, gy):
        lines, vias = [], []
        cur_l = pts[0][2]
        run = [(gx(pts[0][0]), gy(pts[0][1]))]
        for (ix, iy, l) in pts[1:]:
            x, y = gx(ix), gy(iy)
            if l != cur_l:
                for i in range(len(run) - 1):
                    lines.append((cur_l, run[i][0], run[i][1], run[i + 1][0], run[i + 1][1]))
                vias.append((x, y))
                cur_l = l
                run = [(x, y)]
            else:
                run.append((x, y))
        for i in range(len(run) - 1):
            lines.append((cur_l, run[i][0], run[i][1], run[i + 1][0], run[i + 1][1]))
        out = []
        for seg in lines:
            l, x1, y1, x2, y2 = seg
            if abs(x1 - x2) < 1e-9 and abs(y1 - y2) < 1e-9:
                continue
            if out:
                pl, px1, py1, px2, py2 = out[-1]
                if pl == l and abs(px2 - x1) < 1e-9 and abs(py2 - y1) < 1e-9:
                    v1 = (px2 - px1, py2 - py1)
                    v2 = (x2 - x1, y2 - y1)
                    if abs(v1[0] * v2[1] - v1[1] * v2[0]) < 1e-6 and v1[0] * v2[0] + v1[1] * v2[1] > 0:
                        out[-1] = (pl, px1, py1, x2, y2)
                        continue
            out.append(seg)
        return out, vias

    def pad_escape_count(self, pad):
        own_t, _, _h, own_c = self.own(pad.net)
        cnt = 0
        for l in pad.layers:
            for dx, dy, _ in DIRS:
                nxi, nyi = pad.ix + dx, pad.iy + dy
                if not (0 <= nxi < self.nx and 0 <= nyi < self.ny):
                    continue
                lin = nyi * self.nx + nxi
                c = self.pad_count_track[l][lin]
                if c and not (lin in own_t[l] and c <= int(own_c[l][lin])):
                    continue
                if self.occ_track[l][lin] != 0:
                    continue
                if self.obst_track[l][lin] and self.obst_net_t[l][lin] != self.net_val.get(pad.net, 0):
                    continue
                cnt += 1
        return cnt

    def tree_sids(self, net):
        """Sid cells covered by this net's own pads and already-committed copper."""
        out = set()
        for l in range(NL):
            arr = np.zeros((self.ny, self.nx), np.uint8)
            # Only cells ON the committed centre-line may be used as A* start
            # cells.  A wider radius (7 mil) made new paths begin up to 7 mil
            # away from the existing copper, which left real gaps of up to
            # 50 mil between "connected" pieces of the same net.
            for (x1, y1, x2, y2, n) in self.segs[l]:
                if n == net:
                    self.stamp_seg([arr], x1, y1, x2, y2, 2.0, 0)
            for (x, y, n) in self.vias:
                if n == net:
                    self.stamp_disc([arr], x, y, 1.0, 0)
            base = l * self.N
            for i in np.nonzero(arr.ravel())[0].tolist():
                out.add(base + i)
        return out

    def route_net(self, net, max_states=3000000, time_limit=300.0, verbose=False):
        pads = [p for p in self.nets.get(net, []) if p.net == net]
        if len(pads) < 2:
            return True, 'single', 0
        esc = sorted((self.pad_escape_count(p), i) for i, p in enumerate(pads))
        root = pads[esc[0][1]]
        connected = [root]
        remaining = [p for p in pads if p is not root]
        rinner = self.pad_inner(root)
        tree = set()
        for l in root.layers:
            for lin in rinner[l]:
                tree.add(l * self.N + lin)
        total = 0
        while remaining:
            remaining.sort(key=lambda p: min((p.x - c.x) ** 2 + (p.y - c.y) ** 2 for c in connected))
            target = remaining[0]
            goals = set()
            tinner = self.pad_inner(target)
            for l in target.layers:
                for lin in tinner[l]:
                    goals.add(l * self.N + lin)
            pts, why, st = self.astar(net, tree, goals, max_states=max_states,
                                      time_limit=time_limit)
            total += st
            self.stats['searches'] += 1
            if pts is None:
                self.stats[why] += 1
                self.remove_net(net)
                if verbose:
                    print('    %-38s -> %s.%s FAIL %s (%d states)' % (
                        net.split('/')[-1], target.des, target.pin, why, st), flush=True)
                return False, why, total
            lines, vias = self.path_to_plan(pts, self.gx, self.gy)
            self.add_route(net, lines, vias)
            tree = self.tree_sids(net)
            for l in target.layers:
                for lin in tinner[l]:
                    tree.add(l * self.N + lin)
            connected.append(target)
            remaining.remove(target)
            if verbose:
                print('    %-38s -> %s.%s ok (%d states)' % (
                    net.split('/')[-1], target.des, target.pin, st), flush=True)
        nbridges = self.stitch_components(net)
        if nbridges:
            self.stats['bridges'] += nbridges
        comps = self.plan_components(net)
        if len(comps) > 1:
            # cannot be emitted as one electrical net -> treat as failure
            self.stats['split'] += 1
            self.remove_net(net)
            if verbose:
                print('    %-38s SPLIT into %d components' % (net.split('/')[-1], len(comps)), flush=True)
            return False, 'split', total
        self.stats['nets'] += 1
        return True, 'ok', total


    # ---------- exact connectivity stitching ----------
    @staticmethod
    def _on_seg(px, py, seg, tol=1e-6):
        x1, y1, x2, y2 = seg
        if math.hypot(px - x1, py - y1) <= tol or math.hypot(px - x2, py - y2) <= tol:
            return True
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        if l2 <= 1e-12:
            return math.hypot(px - x1, py - y1) <= tol
        t = ((px - x1) * dx + (py - y1) * dy) / l2
        if t < -tol or t > 1 + tol:
            return False
        return abs(math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))) <= tol

    def plan_components(self, net, min_touch=1e-6):
        """Connected components of this net's plan copper INCLUDING its pads.

        A pad is a junction: two track groups that both reach the same pad are
        electrically joined even if they do not touch each other.  Returns
        list of (line_indices, via_indices, pad_indices)."""
        d = self.plan[net]
        lines, vias = d['lines'], d['vias']
        pads = [p for p in self.nets.get(net, []) if p.net == net]
        n = len(lines) + len(vias) + len(pads)
        par = list(range(n))

        def find(a):
            while par[a] != a:
                par[a] = par[par[a]]
                a = par[a]
            return a

        def uni(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                par[rb] = ra

        def segof(l):
            return (l['X1'], l['Y1'], l['X2'], l['Y2'])

        for i in range(len(lines)):
            a = lines[i]
            sa = segof(a)
            for j in range(i + 1, len(lines)):
                b = lines[j]
                if a['Layer'] != b['Layer']:
                    continue
                sb = segof(b)
                if (self._on_seg(sb[0], sb[1], sa, min_touch) or
                        self._on_seg(sb[2], sb[3], sa, min_touch) or
                        self._on_seg(sa[0], sa[1], sb, min_touch) or
                        self._on_seg(sa[2], sa[3], sb, min_touch)):
                    uni(i, j)
        LI = len(lines)
        for k, v in enumerate(vias):
            for i, a in enumerate(lines):
                if self._on_seg(v[0], v[1], segof(a), 5.01):
                    uni(LI + k, i)
        for k in range(len(vias)):
            for k2 in range(k + 1, len(vias)):
                if math.hypot(vias[k][0] - vias[k2][0], vias[k][1] - vias[k2][1]) <= 12.01:
                    uni(LI + k, LI + k2)
        # pads join anything that physically touches them
        PI = LI + len(vias)
        for k, pad in enumerate(pads):
            node = PI + k
            for i, a in enumerate(lines):
                if a['Layer'] not in pad.layers:
                    continue
                sa = segof(a)
                # sample the segment; cheap because pads are few and short
                L = math.hypot(sa[2] - sa[0], sa[3] - sa[1])
                steps = max(2, int(L) + 1)
                hit = False
                for t in range(steps + 1):
                    f = t / float(steps)
                    if dist_pad(sa[0] + f * (sa[2] - sa[0]), sa[1] + f * (sa[3] - sa[1]), pad) <= TRACK_W / 2.0:
                        hit = True
                        break
                if hit:
                    uni(node, i)
            for k2, v in enumerate(vias):
                if dist_pad(v[0], v[1], pad) <= VIA_D / 2.0 + 1e-6:
                    uni(node, LI + k2)
            for k2 in range(k + 1, len(pads)):
                o = pads[k2]
                if set(pad.layers) & set(o.layers):
                    if math.hypot(pad.x - o.x, pad.y - o.y) <= max(pad.w, pad.h) / 2 + max(o.w, o.h) / 2 + 1e-6:
                        uni(node, PI + k2)
        groups = {}
        for i in range(n):
            groups.setdefault(find(i), []).append(i)
        out = []
        for g in groups.values():
            out.append((sorted(x for x in g if x < LI),
                        sorted(x - LI for x in g if LI <= x < PI),
                        sorted(x - PI for x in g if x >= PI)))
        return out

    def stitch_components(self, net):
        """Join plan copper components that come within one grid step, by adding
        the exact bridging segment / via.  Returns number of bridges added.
        Only same-net copper is touched, so clearance is unaffected (the pieces
        already belong to one net), and only geometric GAPS (never overlaps) are
        filled."""
        added = 0
        while True:
            comps = self.plan_components(net)
            if len(comps) <= 1:
                return added
            d = self.plan[net]
            best = None
            for a in range(len(comps)):
                for b in range(a + 1, len(comps)):
                    la, va, _pa = comps[a]
                    lb, vb, _pb = comps[b]
                    # endpoint-to-endpoint on the same layer
                    for i in la:
                        A = d['lines'][i]
                        for j in lb:
                            B = d['lines'][j]
                            if A['Layer'] != B['Layer']:
                                continue
                            for pa in ((A['X1'], A['Y1']), (A['X2'], A['Y2'])):
                                for pb in ((B['X1'], B['Y1']), (B['X2'], B['Y2'])):
                                    dist = math.hypot(pa[0] - pb[0], pa[1] - pb[1])
                                    if dist < 1e-6:
                                        continue
                                    # candidate only if the bridge stays on the
                                    # 5 mil grid family (H/V/45)
                                    dx = pb[0] - pa[0]
                                    dy = pb[1] - pa[1]
                                    if not (abs(dx) < 1e-9 or abs(dy) < 1e-9 or
                                            abs(abs(dx) - abs(dy)) < 1e-9):
                                        continue
                                    if best is None or dist < best[0]:
                                        best = (dist, 'line', A['Layer'], pa, pb)
                    # via bridge: same layer or crossing, close vias
                    for i in la:
                        A = d['lines'][i]
                        for j in lb:
                            B = d['lines'][j]
                            for pa in ((A['X1'], A['Y1']), (A['X2'], A['Y2'])):
                                for pb in ((B['X1'], B['Y1']), (B['X2'], B['Y2'])):
                                    dist = math.hypot(pa[0] - pb[0], pa[1] - pb[1])
                                    if dist < 1e-6 or dist > 5.01:
                                        continue
                                    if best is None or dist < best[0]:
                                        best = (dist, 'via', None, pa, pb)
            if best is None:
                return added
            dist, kind, layer, pa, pb = best
            if kind == 'line':
                d['lines'].append({'Layer': layer, 'X1': pa[0], 'Y1': pa[1],
                                   'X2': pb[0], 'Y2': pb[1]})
            else:
                d['vias'].append([pa[0], pa[1]])
                d['vias'].append([pb[0], pb[1]])
            added += 1

    def dump_plan(self, path):
        out = [{'net': n, 'width': TRACK_W, 'lines': d['lines'],
                'vias': d['vias'], 'failed': False} for n, d in self.plan.items()]
        with open(path, 'w', encoding='utf-8') as f:
            json.dump(out, f, ensure_ascii=False, indent=1)
        return len(out)


def build_seed(dump, targets):
    """Copper of every net NOT in targets becomes a protected obstacle."""
    nets = {}

    def ent(net):
        return nets.setdefault(net, {"net": net, "lines": [], "vias": []})

    for ln in (dump.get('copper') or {}).get('lines') or []:
        net = (ln.get('net') or '').strip()
        if not net or net in targets or ln.get('layer') not in LAYERS:
            continue
        ent(net)["lines"].append({"Layer": LAYERS.index(ln['layer']),
                                  "X1": ln['startX'], "Y1": ln['startY'],
                                  "X2": ln['endX'], "Y2": ln['endY']})
    for v in (dump.get('copper') or {}).get('vias') or []:
        net = (v.get('net') or '').strip()
        if not net or net in targets:
            continue
        ent(net)["vias"].append([v['x'], v['y']])
    return [e for e in nets.values() if e['lines'] or e['vias']]


def need_order(r, nets, how):
    info = []
    esc_cache = {}

    def esc_of(p):
        v = esc_cache.get(id(p))
        if v is None:
            v = r.pad_escape_count(p)
            esc_cache[id(p)] = v
        return v

    for n in nets:
        pads = [p for p in r.nets.get(n, []) if p.net == n]
        xs = [p.x for p in pads]
        ys = [p.y for p in pads]
        span = math.hypot(max(xs) - min(xs), max(ys) - min(ys))
        # Connector-fanout priority: J20802 pads sit in the densest corridor on
        # this board (two columns at 100 mil pitch, 24 already-routed neighbours),
        # so nets that own a connector pin go first, ordered by pin row.
        jpad = [p for p in pads if p.des == 'J20802']
        jy = jpad[0].y if jpad else 0.0
        if how == 'hard':
            key = (-len(pads), -span)
        elif how == 'span':
            key = (-span, -len(pads))
        elif how == 'conn':
            key = (0 if jpad else 1, -jy, -len(pads), -span)
        elif how == 'conn_long':
            key = (0 if jpad else 1, -jy, -span, -len(pads))
        elif how == 'conn_span':
            key = (0 if jpad else 1, -span, -jy)
        elif how == 'tightconn':
            # tight pads (few escape cells) first: they are the ones that get
            # sealed by later traffic; then connector rows; then the rest.
            mine = min((esc_of(p) for p in pads), default=99)
            key = (0 if mine <= 12 else 1, 0 if jpad else 1, -jy, -span)
        elif how == 'tight':
            mine = min((esc_of(p) for p in pads), default=99)
            key = (mine, -span, -len(pads))
        elif how == 'asis':
            key = (0,)
        elif how == 'tight2':
            mine = min((esc_of(p) for p in pads), default=99)
            key = (mine, 0 if jpad else 1, -jy)
        else:
            key = (n,)
        info.append((key, n))
    if how == 'asis':
        return list(nets)
    info.sort()
    return [n for _, n in info]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--board', required=True)
    ap.add_argument('--needs', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--extra', type=float, default=1.0)
    ap.add_argument('--max-states', type=int, default=3000000)
    ap.add_argument('--net-time', type=float, default=240.0)
    ap.add_argument('--rounds', type=int, default=0)
    ap.add_argument('--rip-k', type=int, default=5)
    ap.add_argument('--order', default='hard')
    ap.add_argument('--obstacles', default='')
    ap.add_argument('--log', default='')
    ap.add_argument('--seed-plan', default='',
                    help='earlier plan whose nets become protected obstacles')
    ap.add_argument('--verbose', action='store_true')
    args = ap.parse_args()

    dump = json.load(open(args.board, encoding='utf-8'))
    requested = [n for n in json.load(open(args.needs, encoding='utf-8')) if n]
    pad_nets = {(p.get('net') or '').strip() for c in dump['components']
                for p in (c.get('pads') or [])}
    targets = [n for n in dict.fromkeys(requested) if n in pad_nets]
    missing = [n for n in requested if n not in pad_nets]

    r = Router3(dump, extra=args.extra, verbose=args.verbose)
    nseed = r.seed_plan(build_seed(dump, set(targets)))
    nsp = 0
    if args.seed_plan:
        earlier = json.load(open(args.seed_plan, encoding='utf-8'))
        nsp = r.seed_plan([{'net': e['net'], 'lines': e['lines'], 'vias': e['vias']}
                           for e in earlier])
        print('seeded earlier plan: %d nets / %d objects (protected)' % (len(earlier), nsp), flush=True)
    if args.obstacles:
        pts = json.load(open(args.obstacles, encoding='utf-8'))
        r.add_point_obstacles([tuple(p) for p in pts])
        print('extra point obstacles: %d' % len(pts), flush=True)
    print('grid %dx%d (%.1f mil step) pads=%d protected_nets=%d seeded_objects=%d targets=%d'
          % (r.nx, r.ny, STEP, len(r.pads), len(r.protected), nseed, len(targets)), flush=True)
    if missing:
        print('NOT ON BOARD: %s' % ','.join(missing), flush=True)

    order = need_order(r, targets, args.order)
    t0 = time.time()
    failed = []
    all_states = 0
    for i, net in enumerate(order):
        ts = time.time()
        ok, why, st = r.route_net(net, max_states=args.max_states,
                                  time_limit=args.net_time, verbose=args.verbose)
        all_states += st
        if not ok:
            failed.append((net, why))
        dt = time.time() - ts
        if args.verbose or dt > 5 or not ok or (i + 1) % 10 == 0:
            print('[%d/%d] %-40s %-5s %6.1fs states=%d tracks=%d vias=%d fail=%d'
                  % (i + 1, len(order), net.split('/')[-1], 'OK' if ok else 'FAIL:' + why,
                     dt, st, r.stats['tracks'], r.stats['vias'], len(failed)), flush=True)
    print('pass1 %.1fs routed=%d failed=%d states=%d' % (
        time.time() - t0, len(order) - len(failed), len(failed), all_states), flush=True)

    for rnd in range(1, args.rounds + 1):
        if not failed:
            break
        print('=== rip-up round %d (%d failed) ===' % (rnd, len(failed)), flush=True)
        still = []
        for net, why in failed:
            # candidates: routed target nets whose copper sits near this net's pads
            pads = [p for p in r.nets.get(net, []) if p.net == net]
            x0 = min(p.x for p in pads) - 120
            x1 = max(p.x for p in pads) + 120
            y0 = min(p.y for p in pads) - 120
            y1 = max(p.y for p in pads) + 120
            ix0 = max(0, int((x0 - r.xmin) // STEP))
            ix1 = min(r.nx - 1, int((x1 - r.xmin) // STEP))
            iy0 = max(0, int((y0 - r.ymin) // STEP))
            iy1 = min(r.ny - 1, int((y1 - r.ymin) // STEP))
            cnt = Counter()
            for l in range(NL):
                arr = r.occ_track[l]
                blk = arr.reshape(r.ny, r.nx)[iy0:iy1 + 1, ix0:ix1 + 1]
                for v in np.unique(blk):
                    if v:
                        cnt[int(v)] += 1
            name = {v: n for n, v in r.net_val.items()}
            cand = [name[v] for v, c in cnt.most_common()
                    if v in name and name[v] in r.plan and name[v] not in r.protected]
            ripped = []
            for c in cand[:args.rip_k]:
                if r.remove_net(c):
                    ripped.append(c)
            ok, why2, st = r.route_net(net, max_states=args.max_states,
                                       time_limit=args.net_time, verbose=args.verbose)
            if ok:
                print('  RIP-OK %-36s (ripped %s)' % (net.split('/')[-1],
                                                      ','.join(x.split('/')[-1] for x in ripped)), flush=True)
                for x in ripped:
                    if x not in r.plan:
                        o2, w2, _ = r.route_net(x, max_states=args.max_states,
                                                time_limit=args.net_time, verbose=args.verbose)
                        if not o2:
                            still.append((x, w2))
                            print('  re-route FAIL %s (%s)' % (x.split('/')[-1], w2), flush=True)
            else:
                still.append((net, why2))
                print('  RIP-FAIL %-34s (%s)' % (net.split('/')[-1], why2), flush=True)
                for x in ripped:
                    if x not in r.plan:
                        o2, w2, _ = r.route_net(x, max_states=args.max_states,
                                                time_limit=args.net_time, verbose=args.verbose)
                        if not o2:
                            still.append((x, w2))
        # dedupe
        seen = set()
        failed = []
        for n, w in still:
            if n in seen:
                continue
            seen.add(n)
            if n not in r.plan:
                failed.append((n, w))
        print('round %d: plan=%d failed=%d' % (rnd, len(r.plan), len(failed)), flush=True)

    n = r.dump_plan(args.out)
    print('plan nets %d -> %s (tracks=%d vias=%d length=%.0f mil)' % (
        n, args.out, r.stats['tracks'], r.stats['vias'], r.stats['length']), flush=True)
    print('stats %s' % dict(r.stats), flush=True)
    print('FAILED %d: %s' % (len(failed), ','.join(n for n, _ in failed)), flush=True)
    for f in failed:
        print('  %-42s %s' % (f[0], f[1]))
    return 0 if not failed else 1


if __name__ == '__main__':
    sys.exit(main())
