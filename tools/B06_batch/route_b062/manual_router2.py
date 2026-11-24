#!/usr/bin/env python3
"""B06-2_CONV2 offline 6-layer manual router (mask-accelerated v2).

A* maze router on a 5 mil grid, 8 directions (H/V/45) and layer changes by vias.
Static pad masks + incremental copper occupancy masks give fast clearance tests.
Emits plan-apply JSON (mil, y-up, plan layer index) + preview SVG + statistics.

No editor access. No EasyEDA autorouter.
"""
import argparse
import heapq
import json
import math
import sys
import time
from collections import defaultdict

import numpy as np

STEP = 5.0
TRACK_W = 10.0
CLR = 6.0
PAD_MARGIN = CLR + TRACK_W / 2.0            # 11
TRACK_CLEAR = TRACK_W + CLR                 # 16
VIA_D = 24.0
VIA_R = VIA_D / 2.0
VIA_PAD_MARGIN = CLR + VIA_R                # 18
VIA_TRACK_CLEAR = VIA_R + TRACK_W / 2.0 + CLR   # 23
VIA_VIA_CLEAR = VIA_D + CLR                 # 30
EDGE_TRACK = 15.0
EDGE_VIA = 22.0
TURN_COST = 6.0
VIA_COST = 120.0
# layer direction preference: 0 free, 1 horizontal, 2 vertical
LAYER_PREF = [0, 0, 1, 1, 2, 2]
DIR_PENALTY = 4.0
H_WEIGHT = 1.15

SQ2 = math.sqrt(2.0)
DIRS = [(1, 0, STEP), (-1, 0, STEP), (0, 1, STEP), (0, -1, STEP),
        (1, 1, STEP * SQ2), (1, -1, STEP * SQ2), (-1, 1, STEP * SQ2), (-1, -1, STEP * SQ2)]


def mmnorm(v):
    return v * 1000.0 / 25.4 if abs(v) < 10 else v


class Pad:
    __slots__ = ('des', 'pin', 'net', 'x', 'y', 'kind', 'w', 'h', 'rot',
                 'layers', 'ix', 'iy', 'rmin')

    def __init__(self, des, pin, net, x, y, kind, w, h, rot, layers):
        self.des, self.pin, self.net = des, pin, net
        self.x, self.y = x, y
        self.kind, self.w, self.h, self.rot = kind, w, h, rot
        self.layers = layers
        self.rmin = min(w, h) / 2.0


def dist_pad(px, py, pad):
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
        qx = abs(lx) - pad.w / 2.0
        qy = abs(ly) - pad.h / 2.0
        if qx <= 0 and qy <= 0:
            return max(qx, qy)
        return math.hypot(max(qx, 0.0), max(qy, 0.0))
    if pad.kind == 'OVAL':
        if pad.w >= pad.h:
            a = (pad.w - pad.h) / 2.0
            t = max(-a, min(a, lx))
            return math.hypot(lx - t, ly) - pad.h / 2.0
        a = (pad.h - pad.w) / 2.0
        t = max(-a, min(a, ly))
        return math.hypot(lx, ly - t) - pad.w / 2.0
    if abs(pad.w - pad.h) < 1e-6:
        return math.hypot(lx, ly) - pad.w / 2.0
    return math.hypot(lx, ly) - max(pad.w, pad.h) / 2.0


def dist_pad_vec(px, py, pad):
    """Vectorized distance to pad for numpy arrays (broadcast shapes)."""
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
    if pad.kind == 'OVAL':
        if pad.w >= pad.h:
            a = (pad.w - pad.h) / 2.0
            t = np.clip(lx, -a, a)
            return np.hypot(lx - t, ly) - pad.h / 2.0
        a = (pad.h - pad.w) / 2.0
        t = np.clip(ly, -a, a)
        return np.hypot(lx, ly - t) - pad.w / 2.0
    if abs(pad.w - pad.h) < 1e-6:
        return np.hypot(lx, ly) - pad.w / 2.0
    return np.hypot(lx, ly) - max(pad.w, pad.h) / 2.0


class Router:
    def __init__(self, dump, verbose=False):
        self.verbose = verbose
        self.LAYERS = [1, 2, 15, 16, 17, 18]
        self.NL = len(self.LAYERS)
        ob = dump['outline']['bbox']
        self.xmin, self.ymin = ob['minX'], ob['minY']
        self.xmax, self.ymax = ob['maxX'], ob['maxY']
        self.nx = int(math.floor((self.xmax - self.xmin) / STEP)) + 1
        self.ny = int(math.floor((self.ymax - self.ymin) / STEP)) + 1
        self.N = self.nx * self.ny
        self.net_ids = {}
        self.net_val = {}

        self.pads = []
        self.nets = defaultdict(list)
        for c in dump['components']:
            for p in c.get('pads', []):
                net = (p.get('net') or '').strip()
                sh = p.get('shape') or []
                if len(sh) < 3:
                    continue
                w = mmnorm(sh[1])
                h = mmnorm(sh[2])
                rot = p.get('rotation') or 0
                pl = p.get('layer')
                if pl == 12 or p.get('hole'):
                    layers = list(range(self.NL))
                elif pl in self.LAYERS:
                    layers = [self.LAYERS.index(pl)]
                elif pl == 2:
                    layers = [self.LAYERS.index(2)]
                elif pl == 1:
                    layers = [self.LAYERS.index(1)]
                else:
                    layers = list(range(self.NL))
                pad = Pad(c['designator'], p.get('padNumber'), net,
                          p['x'], p['y'], sh[0], w, h, rot, layers)
                pad.ix, pad.iy = self.snap(pad.x, pad.y)
                self.pads.append(pad)
                if net:
                    self.nets[net].append(pad)

        # net ids: all nets including power (obstacles only for power)
        for i, n in enumerate(sorted(self.nets)):
            self.net_ids[n] = i + 1
            self.net_val[n] = i + 1

        self._build_pad_masks()
        self.occ_track = [np.zeros(self.N, np.int16) for _ in range(self.NL)]
        self.occ_via = [np.zeros(self.N, np.int16) for _ in range(self.NL)]
        self.segs = [[] for _ in range(self.NL)]
        self.vias = []
        self.plan = {}
        self.protected = set()
        self.stats = {'nets': 0, 'failed': [], 'tracks': 0, 'vias': 0, 'length': 0.0}

    # ---------- geometry ----------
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
        D = dist_pad_vec(X, Y, pad)
        return ix0, ix1, iy0, iy1, D

    def _build_pad_masks(self):
        self.pad_mask_track = [np.zeros((self.ny, self.nx), np.uint8) for _ in range(self.NL)]
        self.pad_mask_via = [np.zeros((self.ny, self.nx), np.uint8) for _ in range(self.NL)]
        self.pad_count_track = [np.zeros((self.ny, self.nx), np.uint8) for _ in range(self.NL)]
        self.pad_count_via = [np.zeros((self.ny, self.nx), np.uint8) for _ in range(self.NL)]
        for p in self.pads:
            for l in p.layers:
                c = self._pad_cells(p, PAD_MARGIN)
                if c:
                    ix0, ix1, iy0, iy1, D = c
                    m = D < PAD_MARGIN + 2.0
                    self.pad_mask_track[l][iy0:iy1 + 1, ix0:ix1 + 1] |= m.astype(np.uint8)
                    self.pad_count_track[l][iy0:iy1 + 1, ix0:ix1 + 1] += m.astype(np.uint8)
                c = self._pad_cells(p, VIA_PAD_MARGIN)
                if c:
                    ix0, ix1, iy0, iy1, D = c
                    m = D < VIA_PAD_MARGIN + 2.0
                    self.pad_mask_via[l][iy0:iy1 + 1, ix0:ix1 + 1] |= m.astype(np.uint8)
                    self.pad_count_via[l][iy0:iy1 + 1, ix0:ix1 + 1] += m.astype(np.uint8)
        self.pad_mask_track = [a.ravel() for a in self.pad_mask_track]
        self.pad_mask_via = [a.ravel() for a in self.pad_mask_via]
        self.pad_count_track = [a.ravel() for a in self.pad_count_track]
        self.pad_count_via = [a.ravel() for a in self.pad_count_via]

    def own_sets(self, net):
        own_t = [set() for _ in range(self.NL)]
        own_v = [set() for _ in range(self.NL)]
        for p in self.nets.get(net, []):
            for l in p.layers:
                c = self._pad_cells(p, PAD_MARGIN)
                if c:
                    ix0, ix1, iy0, iy1, D = c
                    ys, xs = np.nonzero(D < PAD_MARGIN + 2.0)
                    for yy, xx in zip(ys, xs):
                        own_t[l].add((iy0 + yy) * self.nx + (ix0 + xx))
                c = self._pad_cells(p, VIA_PAD_MARGIN)
                if c:
                    ix0, ix1, iy0, iy1, D = c
                    ys, xs = np.nonzero(D < VIA_PAD_MARGIN + 2.0)
                    for yy, xx in zip(ys, xs):
                        own_v[l].add((iy0 + yy) * self.nx + (ix0 + xx))
        return own_t, own_v

    # ---------- masks ----------
    def stamp_seg(self, arrs, x1, y1, x2, y2, radius, val):
        r = radius + 2.5
        ix0 = max(0, int(math.floor((min(x1, x2) - r - self.xmin) / STEP)))
        ix1 = min(self.nx - 1, int(math.ceil((max(x1, x2) + r - self.xmin) / STEP)))
        iy0 = max(0, int(math.floor((min(y1, y2) - r - self.ymin) / STEP)))
        iy1 = min(self.ny - 1, int(math.ceil((max(y1, y2) + r - self.ymin) / STEP)))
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
        m = D < r
        for arr in arrs:
            arr = arr.reshape(self.ny, self.nx)
            sub = arr[iy0:iy1 + 1, ix0:ix1 + 1]
            sub[m & ((sub == 0) | (sub == val))] = val

    def stamp_disc(self, arrs, x, y, radius, val):
        r = radius + 2.5
        ix0 = max(0, int(math.floor((x - r - self.xmin) / STEP)))
        ix1 = min(self.nx - 1, int(math.ceil((x + r - self.xmin) / STEP)))
        iy0 = max(0, int(math.floor((y - r - self.ymin) / STEP)))
        iy1 = min(self.ny - 1, int(math.ceil((y + r - self.ymin) / STEP)))
        xs = self.xmin + np.arange(ix0, ix1 + 1) * STEP
        ys = self.ymin + np.arange(iy0, iy1 + 1) * STEP
        X, Y = np.meshgrid(xs, ys)
        D = np.hypot(X - x, Y - y)
        m = D < r
        for arr in arrs:
            arr = arr.reshape(self.ny, self.nx)
            sub = arr[iy0:iy1 + 1, ix0:ix1 + 1]
            sub[m & ((sub == 0) | (sub == val))] = val

    def commit_segment(self, x1, y1, x2, y2, net, layer):
        val = self.net_val[net]
        self.stamp_seg([self.occ_track[layer], self.occ_via[layer]], x1, y1, x2, y2,
                       TRACK_CLEAR, val)
        # occ_via needs track clearance 23 for via placement
        self.stamp_seg([self.occ_via[layer]], x1, y1, x2, y2, VIA_TRACK_CLEAR, val)
        self.segs[layer].append((x1, y1, x2, y2, net))

    def commit_via(self, x, y, net):
        val = self.net_val[net]
        for l in range(self.NL):
            self.stamp_disc([self.occ_track[l]], x, y, VIA_TRACK_CLEAR, val)
            self.stamp_disc([self.occ_via[l]], x, y, VIA_VIA_CLEAR, val)
        self.vias.append((x, y, net))

    # ---------- A* ----------
    def route_pair(self, net, startpad, goalpad, max_states=1200000, h_weight=None):
        nx, ny, NL = self.nx, self.ny, self.NL
        val = self.net_val[net]
        hw = H_WEIGHT if h_weight is None else h_weight
        gx0, gy0 = self.gx(goalpad.ix), self.gy(goalpad.iy)
        goal_nodes = {(goalpad.ix, goalpad.iy, l) for l in goalpad.layers}
        own_t, own_v = self.own_sets(net)
        vcache = {}

        def track_blocked(l, idx):
            cnt = self.pad_count_track[l][idx]
            if cnt:
                if not (idx in own_t[l] and cnt == 1):
                    return True
            v = self.occ_track[l][idx]
            return v != 0 and v != val

        def via_ok_at(ix, iy):
            key = iy * nx + ix
            if key in vcache:
                return vcache[key]
            idx = iy * nx + ix
            ok = True
            for l in range(NL):
                cnt = self.pad_count_via[l][idx]
                if cnt:
                    ok = False
                    break
                v = self.occ_via[l][idx]
                if v != 0 and v != val:
                    ok = False
                    break
            vcache[key] = ok
            return ok

        sx, sy = startpad.ix, startpad.iy
        common = [l for l in startpad.layers if l in goalpad.layers]
        start_l = (common or startpad.layers)[0]
        start = (sx, sy, start_l)
        h0 = math.hypot(self.gx(sx) - gx0, self.gy(sy) - gy0)

        heap = [(h0 * hw, 0.0, start, -1)]
        g = {start: 0.0}
        parent = {}
        closed = set()
        states = 0
        while heap:
            f, gc, node, d = heapq.heappop(heap)
            if node in closed:
                continue
            closed.add(node)
            states += 1
            if self.verbose and states % 50000 == 0:
                print('      ...states=%d heap=%d' % (states, len(heap)), flush=True)
            if states > max_states:
                return None, 'budget'
            ix, iy, l = node
            if node in goal_nodes:
                pts = [node]
                cur = node
                while cur in parent:
                    cur = parent[cur]
                    pts.append(cur)
                pts.reverse()
                return pts, 'ok'
            x = self.xmin + ix * STEP
            y = self.ymin + iy * STEP
            for di, (dx, dy, step) in enumerate(DIRS):
                nxi = ix + dx
                nyi = iy + dy
                if nxi < 0 or nyi < 0 or nxi >= nx or nyi >= ny:
                    continue
                nid = (nxi, nyi, l)
                if nid in closed:
                    continue
                idx = nyi * nx + nxi
                if track_blocked(l, idx):
                    continue
                x2 = self.xmin + nxi * STEP
                y2 = self.ymin + nyi * STEP
                if x < self.xmin + EDGE_TRACK or x > self.xmax - EDGE_TRACK or y < self.ymin + EDGE_TRACK or y > self.ymax - EDGE_TRACK:
                    continue
                add = step + (TURN_COST if d >= 0 and d != di else 0.0)
                if LAYER_PREF[l] == 1 and dy != 0:
                    add += DIR_PENALTY
                elif LAYER_PREF[l] == 2 and dx != 0:
                    add += DIR_PENALTY
                ng = gc + add
                if ng < g.get(nid, 1e18):
                    g[nid] = ng
                    parent[nid] = node
                    hh = math.hypot(x2 - gx0, y2 - gy0)
                    heapq.heappush(heap, (ng + hw * hh, ng, nid, di))
            if via_ok_at(ix, iy):
                for l2 in range(NL):
                    if l2 == l:
                        continue
                    nid = (ix, iy, l2)
                    if nid in closed:
                        continue
                    ng = gc + VIA_COST
                    if ng < g.get(nid, 1e18):
                        g[nid] = ng
                        parent[nid] = node
                        hh = math.hypot(x - gx0, y - gy0)
                        heapq.heappush(heap, (ng + hw * hh, ng, nid, -1))
        return None, 'unreachable'

    def path_to_plan(self, pts):
        lines = []
        vias = []
        cur_l = pts[0][2]
        run = [(self.gx(pts[0][0]), self.gy(pts[0][1]))]
        for (ix, iy, l) in pts[1:]:
            x, y = self.gx(ix), self.gy(iy)
            if l != cur_l:
                if len(run) >= 2:
                    for i in range(len(run) - 1):
                        lines.append((cur_l, run[i][0], run[i][1], run[i + 1][0], run[i + 1][1]))
                vias.append((x, y))
                cur_l = l
                run = [(x, y)]
            else:
                run.append((x, y))
        if len(run) >= 2:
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

    def add_net_route(self, net, lines, vias):
        plan = self.plan.setdefault(net, {'lines': [], 'vias': []})
        for (l, x1, y1, x2, y2) in lines:
            plan['lines'].append({'Layer': l, 'X1': x1, 'Y1': y1, 'X2': x2, 'Y2': y2})
            self.commit_segment(x1, y1, x2, y2, net, l)
            self.stats['tracks'] += 1
            self.stats['length'] += math.hypot(x2 - x1, y2 - y1)
        for (x, y) in vias:
            plan['vias'].append([x, y])
            self.commit_via(x, y, net)
            self.stats['vias'] += 1

    def seed_plan(self, entries):
        """Seed existing (already applied) copper as obstacles + protected nets."""
        n = 0
        for e in entries:
            net = e.get('net')
            if net not in self.net_val:
                continue
            for ln in e.get('lines', []):
                self.commit_segment(ln['X1'], ln['Y1'], ln['X2'], ln['Y2'], net, int(ln['Layer']))
                n += 1
            for v in e.get('vias', []):
                self.commit_via(float(v[0]), float(v[1]), net)
                n += 1
            self.protected.add(net)
        return n

    def remove_net(self, net):
        if net in self.protected:
            return
        self.plan.pop(net, None)
        for l in range(self.NL):
            self.segs[l] = [s for s in self.segs[l] if s[4] != net]
        self.vias = [v for v in self.vias if v[2] != net]
        self.rebuild_occ()

    def rebuild_occ(self):
        self.occ_track = [np.zeros(self.N, np.int16) for _ in range(self.NL)]
        self.occ_via = [np.zeros(self.N, np.int16) for _ in range(self.NL)]
        for l in range(self.NL):
            for (x1, y1, x2, y2, n) in list(self.segs[l]):
                val = self.net_val[n]
                self.stamp_seg([self.occ_track[l], self.occ_via[l]], x1, y1, x2, y2, TRACK_CLEAR, val)
                self.stamp_seg([self.occ_via[l]], x1, y1, x2, y2, VIA_TRACK_CLEAR, val)
        for (x, y, n) in list(self.vias):
            val = self.net_val[n]
            for l in range(self.NL):
                self.stamp_disc([self.occ_track[l]], x, y, VIA_TRACK_CLEAR, val)
                self.stamp_disc([self.occ_via[l]], x, y, VIA_VIA_CLEAR, val)

    # ---------- ordering ----------
    def net_order(self):
        """Order: nets touching the constrained right-hand LED/Q/R module first
        (long approaches before short local links), then mid-board multi-pin
        buses, then remaining two-pin nets."""
        groups = {'right': [], 'bus5': [], 'other_multi': [], 'global': [], 'two_long': []}
        for net, pads in self.nets.items():
            if net in ('GND', '+5V', '+VLED'):
                continue
            ps = [p for p in pads if p.net == net]
            if len(ps) < 2:
                continue
            xs = [p.x for p in ps]
            span = max(xs) - min(xs)
            if max(xs) > 3400:
                # group by LED module row (122 mil pitch) so each LED/Q/R block
                # is fully routed before the next one is touched
                yr = max(ps, key=lambda p: p.x).y
                row = int(round(-yr / 122.0))
                groups['right'].append((row, span, net))
            elif len(ps) >= 6:
                groups['global'].append(net)
            elif len(ps) == 5:
                groups['bus5'].append(net)
            elif len(ps) >= 3:
                groups['other_multi'].append(net)
            else:
                groups['two_long'].append((span, net))
        groups['right'].sort()                 # by module row, short links first
        groups['right'] = [n for _, _, n in groups['right']]
        groups['two_long'].sort(reverse=True)  # long mid-board links first
        groups['two_long'] = [n for _, n in groups['two_long']]
        for g in ('bus5', 'other_multi', 'global'):
            groups[g].sort()
        groups['local'] = []
        return groups

    def chain_order(self, pads):
        if len(pads) <= 2:
            return list(pads)
        remaining = list(pads)
        remaining.sort(key=lambda p: (p.x, p.y))
        chain = [remaining.pop(0)]
        while remaining:
            last = chain[-1]
            nxt = min(remaining, key=lambda p: (p.x - last.x) ** 2 + (p.y - last.y) ** 2)
            remaining.remove(nxt)
            chain.append(nxt)
        return chain

    def route_net(self, net, max_states=1200000, h_weight=None):
        pads = [p for p in self.nets[net] if p.net == net]
        if len(pads) < 2:
            return True, 'single'
        chain = self.chain_order(pads)
        for a, b in zip(chain, chain[1:]):
            ts = time.time()
            pts, why = self.route_pair(net, a, b, max_states, h_weight)
            if self.verbose:
                print('   pair %s.%s(%s) -> %s.%s(%s): %s %.1fs' % (
                    a.des, a.pin, a.net.split('/')[-1], b.des, b.pin, b.net.split('/')[-1], why, time.time() - ts), flush=True)
            if pts is None:
                self.remove_net(net)
                return False, why
            lines, vias = self.path_to_plan(pts)
            self.add_net_route(net, lines, vias)
        self.stats['nets'] += 1
        return True, 'ok'

    def dump_plan(self, path):
        out = []
        for net, d in self.plan.items():
            out.append({'net': net, 'width': TRACK_W,
                        'lines': d['lines'], 'vias': d['vias'], 'failed': False})
        json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return len(out)

    def preview(self, path):
        # simple SVG: pads + tracks + vias
        W, H = self.xmax - self.xmin, self.ymax - self.ymin
        cols = ['#e6194b', '#3cb44b', '#4363d8', '#f58231', '#911eb4', '#008080', '#9a6324', '#800000']
        s = ['<svg xmlns="http://www.w3.org/2000/svg" width="%d" height="%d" viewBox="0 0 %d %d">' %
             (int(W / 4), int(H / 4), int(W), int(H))]
        s.append('<rect x="0" y="0" width="%d" height="%d" fill="#111"/>' % (int(W), int(H)))
        for p in self.pads:
            x = p.x - self.xmin
            y = self.ymax - p.y
            r = max(p.w, p.h) / 2.0
            s.append('<circle cx="%.1f" cy="%.1f" r="%.1f" fill="#444"/>' % (x, y, r))
        for ni, (net, d) in enumerate(self.plan.items()):
            c = cols[ni % len(cols)]
            for ln in d['lines']:
                x1 = ln['X1'] - self.xmin
                y1 = self.ymax - ln['Y1']
                x2 = ln['X2'] - self.xmin
                y2 = self.ymax - ln['Y2']
                s.append('<line x1="%.1f" y1="%.1f" x2="%.1f" y2="%.1f" stroke="%s" stroke-width="10" stroke-linecap="round"/>' % (x1, y1, x2, y2, c))
            for (x, y) in d['vias']:
                s.append('<circle cx="%.1f" cy="%.1f" r="12" fill="#fff"/>' % (x - self.xmin, self.ymax - y))
        s.append('</svg>')
        open(path, 'w', encoding='utf-8').write('\n'.join(s))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--board', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--preview', default='')
    ap.add_argument('--nets', default='')
    ap.add_argument('--max-states', type=int, default=1200000)
    ap.add_argument('--verbose', action='store_true')
    args = ap.parse_args()

    dump = json.load(open(args.board, encoding='utf-8'))
    t0 = time.time()
    r = Router(dump)
    print('init %.1fs grid %dx%d layers %d' % (time.time() - t0, r.nx, r.ny, r.NL))
    groups = r.net_order()
    print('groups', {k: len(v) for k, v in groups.items()})
    print('pads', len(r.pads), 'signal nets', sum(len(v) for v in groups.values()))

    if args.nets:
        if args.nets in groups:
            nets = groups[args.nets]
        else:
            nets = [n for n in args.nets.split(',') if n]
    else:
        nets = groups['right'] + groups['bus5'] + groups['other_multi'] + groups['global'] + groups['two_long'] + groups['local']

    t0 = time.time()
    ok = 0
    failed = []
    for i, net in enumerate(nets):
        ts = time.time()
        good, why = r.route_net(net, max_states=args.max_states)
        dt = time.time() - ts
        if good:
            ok += 1
            if args.verbose or dt > 5:
                print('[%d/%d] %s OK %.1fs tracks=%d vias=%d' % (i + 1, len(nets), net, dt, r.stats['tracks'], r.stats['vias']), flush=True)
        else:
            failed.append((net, why))
            print('[%d/%d] %s FAIL (%s) %.1fs' % (i + 1, len(nets), net, why, dt), flush=True)
    print('done %.1fs ok=%d fail=%d tracks=%d vias=%d length=%.0f mil' %
          (time.time() - t0, ok, len(failed), r.stats['tracks'], r.stats['vias'], r.stats['length']))
    for x in failed:
        print('  FAIL', x)
    n = r.dump_plan(args.out)
    print('plan nets', n, '->', args.out)
    if args.preview:
        r.preview(args.preview)
        print('preview ->', args.preview)
    return 0 if not failed else 1


if __name__ == '__main__':
    sys.exit(main())
