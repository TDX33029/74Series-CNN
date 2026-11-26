"""Offline A* router for B09-3_FC2 residual nets.

Differences from manual_router2 that matter here:
  * clearance margins calibrated to the board's live DRC rules
    (clearance 5.98 mil, track-track 4.02 mil, via dia 24.02 mil) plus a safety
    pad, instead of the fixed 13 mil pad mask that seals the dense DIP rows;
  * all pads of a net are connected into one spanning tree (multi-source A*);
  * own-net copper is walkable, other-net copper is a hard obstacle;
  * independent of EDA: pure array + heapq.

Emits plan-apply JSON (layer index 0..5 -> board layers 1,2,15,16,17,18).
"""
import argparse
import heapq
import json
import math
import os
import time
from collections import defaultdict

import numpy as np

LAYERS = [1, 2, 15, 16, 17, 18]
NL = len(LAYERS)

# live board rules (dump.rules)
CLR_PAD = 5.98
CLR_TT = 4.02
TRK_W = 10.0
VIA_D = 24.02
EDGE = 15.0

# routed-geometry margins = required DRC gap + safety
PAD_M = CLR_PAD + TRK_W / 2.0 + 0.35      # 11.33
TRK_M = TRK_W / 2.0 + CLR_TT + TRK_W / 2.0 + 0.35   # 14.37
VIA_M = VIA_D / 2.0 + CLR_PAD + TRK_W / 2.0 + 0.35  # 23.36
VIA_PAD_M = CLR_PAD + VIA_D / 2.0 + 0.35  # 18.34
VIA_VIA_M = VIA_D + CLR_PAD + 0.35        # 30.35

TURN_COST = 6.0
VIA_COST = 150.0
LAYER_PREF = [0, 0, 1, 1, 2, 2]
DIR_PENALTY = 4.0
SQ2 = math.sqrt(2.0)


def mmnorm(v):
    return v * 1000.0 / 25.4 if abs(v) < 10 else v


class Pad:
    __slots__ = ('des', 'pin', 'net', 'x', 'y', 'kind', 'w', 'h', 'rot',
                 'layers', 'ix', 'iy')


class Board:
    def __init__(self, dump, step=5.0):
        self.step = step
        ob = dump['outline']['bbox']
        self.xmin, self.ymin = ob['minX'], ob['minY']
        self.xmax, self.ymax = ob['maxX'], ob['maxY']
        self.nx = int(math.floor((self.xmax - self.xmin) / step)) + 1
        self.ny = int(math.floor((self.ymax - self.ymin) / step)) + 1
        self.N = self.nx * self.ny
        self.dump = dump

        self.pads = []
        self.by_net = defaultdict(list)
        for c in dump['components']:
            for p in c.get('pads', []):
                sh = p.get('shape') or []
                if len(sh) < 3:
                    continue
                w, h = mmnorm(sh[1]), mmnorm(sh[2])
                pl = p.get('layer')
                if pl == 12 or p.get('hole'):
                    lays = list(range(NL))
                elif pl in LAYERS:
                    lays = [LAYERS.index(pl)]
                else:
                    lays = list(range(NL))
                q = Pad()
                q.des = c['designator']
                q.pin = p.get('padNumber')
                q.net = (p.get('net') or '').strip()
                q.x, q.y = p['x'], p['y']
                q.kind, q.w, q.h, q.rot = sh[0], w, h, p.get('rotation') or 0
                q.layers = lays
                q.ix, q.iy = self.snap(q.x, q.y)
                self.pads.append(q)
                if q.net:
                    self.by_net[q.net].append(q)

        self.padT = np.zeros((NL, self.ny, self.nx), np.uint8)
        self.padV = np.zeros((NL, self.ny, self.nx), np.uint8)
        self.occT = np.zeros((NL, self.ny, self.nx), np.uint8)
        self.occV = np.zeros((NL, self.ny, self.nx), np.uint8)
        self._build_pad_masks()
        self._build_copper_masks()

        ilo = int(math.ceil(EDGE / step))
        self.edge_ok = np.zeros((self.ny, self.nx), bool)
        self.edge_ok[ilo:self.ny - ilo, ilo:self.nx - ilo] = True

    def snap(self, x, y):
        return (max(0, min(self.nx - 1, int(round((x - self.xmin) / self.step)))),
                max(0, min(self.ny - 1, int(round((y - self.ymin) / self.step)))))

    def field(self, p, margin):
        st = self.step
        R = max(p.w, p.h) / 2.0 + margin + 2 * st
        ix0 = max(0, int(math.floor((p.x - R - self.xmin) / st)))
        ix1 = min(self.nx - 1, int(math.ceil((p.x + R - self.xmin) / st)))
        iy0 = max(0, int(math.floor((p.y - R - self.ymin) / st)))
        iy1 = min(self.ny - 1, int(math.ceil((p.y + R - self.ymin) / st)))
        if ix1 < ix0 or iy1 < iy0:
            return None
        xs = self.xmin + np.arange(ix0, ix1 + 1) * st
        ys = self.ymin + np.arange(iy0, iy1 + 1) * st
        X, Y = np.meshgrid(xs, ys)
        dx, dy = X - p.x, Y - p.y
        if p.rot:
            a = math.radians(-p.rot)
            c, s = math.cos(a), math.sin(a)
            lx, ly = dx * c - dy * s, dx * s + dy * c
        else:
            lx, ly = dx, dy
        if p.kind == 'RECT':
            qx = np.abs(lx) - p.w / 2.0
            qy = np.abs(ly) - p.h / 2.0
            D = np.where((qx <= 0) & (qy <= 0), np.maximum(qx, qy),
                         np.hypot(np.maximum(qx, 0), np.maximum(qy, 0)))
        elif p.kind == 'OVAL':
            if p.w >= p.h:
                a2 = (p.w - p.h) / 2.0
                t = np.clip(lx, -a2, a2)
                D = np.hypot(lx - t, ly) - p.h / 2.0
            else:
                a2 = (p.h - p.w) / 2.0
                t = np.clip(ly, -a2, a2)
                D = np.hypot(lx, ly - t) - p.w / 2.0
        elif abs(p.w - p.h) < 1e-6:
            D = np.hypot(lx, ly) - p.w / 2.0
        else:
            D = np.hypot(lx, ly) - max(p.w, p.h) / 2.0
        return ix0, ix1, iy0, iy1, D

    def _build_pad_masks(self):
        for q in self.pads:
            for l in q.layers:
                c = self.field(q, PAD_M)
                if c:
                    ix0, ix1, iy0, iy1, D = c
                    self.padT[l, iy0:iy1 + 1, ix0:ix1 + 1] |= (D < PAD_M).astype(np.uint8)
                c = self.field(q, VIA_PAD_M)
                if c:
                    ix0, ix1, iy0, iy1, D = c
                    self.padV[l, iy0:iy1 + 1, ix0:ix1 + 1] |= (D < VIA_PAD_M).astype(np.uint8)

    def stamp(self, arr, x1, y1, x2, y2, radius):
        st = self.step
        ix0 = max(0, int(math.floor((min(x1, x2) - radius - self.xmin) / st)))
        ix1 = min(self.nx - 1, int(math.ceil((max(x1, x2) + radius - self.xmin) / st)))
        iy0 = max(0, int(math.floor((min(y1, y2) - radius - self.ymin) / st)))
        iy1 = min(self.ny - 1, int(math.ceil((max(y1, y2) + radius - self.ymin) / st)))
        if ix1 < ix0 or iy1 < iy0:
            return
        xs = self.xmin + np.arange(ix0, ix1 + 1) * st
        ys = self.ymin + np.arange(iy0, iy1 + 1) * st
        X, Y = np.meshgrid(xs, ys)
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        if l2 <= 1e-9:
            D = np.hypot(X - x1, Y - y1)
        else:
            t = np.clip(((X - x1) * dx + (Y - y1) * dy) / l2, 0.0, 1.0)
            D = np.hypot(X - (x1 + t * dx), Y - (y1 + t * dy))
        arr[iy0:iy1 + 1, ix0:ix1 + 1][D < radius] = 1

    def _build_copper_masks(self):
        cu = self.dump.get('copper') or {}
        for ln in cu.get('lines') or []:
            try:
                l = LAYERS.index(ln.get('layer'))
            except ValueError:
                continue
            self.stamp(self.occT[l], ln['startX'], ln['startY'], ln['endX'], ln['endY'], TRK_M)
            self.stamp(self.occV[l], ln['startX'], ln['startY'], ln['endX'], ln['endY'], VIA_M)
        for v in cu.get('vias') or []:
            x, y = v['x'], v['y']
            rr = int(math.ceil((VIA_VIA_M + 3) / self.step))
            ix, iy = self.snap(x, y)
            ix0, ix1 = max(0, ix - rr), min(self.nx - 1, ix + rr)
            iy0, iy1 = max(0, iy - rr), min(self.ny - 1, iy + rr)
            xs = self.xmin + np.arange(ix0, ix1 + 1) * self.step
            ys = self.ymin + np.arange(iy0, iy1 + 1) * self.step
            X, Y = np.meshgrid(xs, ys)
            D = np.hypot(X - x, Y - y)
            for l in range(NL):
                self.occT[l, iy0:iy1 + 1, ix0:ix1 + 1][D < VIA_M] = 1
                self.occV[l, iy0:iy1 + 1, ix0:ix1 + 1][D < VIA_VIA_M] = 1


class NetRouter:
    def __init__(self, board, net, verbose=False):
        self.b = board
        self.net = net
        self.verbose = verbose
        self.pads = board.by_net[net]
        self.N, self.nx, self.ny, self.step = board.N, board.nx, board.ny, board.step
        # own pad footprints per layer
        self.ownT = np.zeros((NL, board.ny, board.nx), bool)
        self.ownV = np.zeros((NL, board.ny, board.nx), bool)
        for q in self.pads:
            for l in q.layers:
                c = board.field(q, PAD_M)
                if c:
                    ix0, ix1, iy0, iy1, D = c
                    self.ownT[l, iy0:iy1 + 1, ix0:ix1 + 1] |= (D < PAD_M)
                c = board.field(q, VIA_PAD_M)
                if c:
                    ix0, ix1, iy0, iy1, D = c
                    self.ownV[l, iy0:iy1 + 1, ix0:ix1 + 1] |= (D < VIA_PAD_M)
        self.build_masks()

    def build_masks(self):
        b = self.b
        free = np.zeros((NL, b.ny, b.nx), bool)
        for l in range(NL):
            blkPad = b.padT[l].astype(np.int16) - self.ownT[l].astype(np.int16) > 0
            free[l] = (~blkPad) & (b.occT[l] == 0) & b.edge_ok
        self.free_np = free
        via = np.ones((b.ny, b.nx), bool)
        for l in range(NL):
            blkPad = b.padV[l].astype(np.int16) - self.ownV[l].astype(np.int16) > 0
            via &= (~blkPad) & (b.occV[l] == 0)
        via &= b.edge_ok
        self.via_np = via
        self.free = free.reshape(-1).tobytes()
        self.viaok = bytearray(via.reshape(-1).tobytes())
        self.edge = b.edge_ok.reshape(-1).tobytes()

    # ---------- routing ----------
    def own_cells(self, pad):
        """All free cells inside this pad's own footprint, as flat (layer, idx)."""
        b = self.b
        cells = []
        for l in pad.layers:
            c = b.field(pad, PAD_M)
            if not c:
                continue
            ix0, ix1, iy0, iy1, D = c
            ys, xs = np.nonzero(D < PAD_M)
            for yy, xx in zip(ys, xs):
                X, Y = ix0 + xx, iy0 + yy
                if not b.edge_ok[Y, X]:
                    continue
                if self.free[l * b.N + Y * b.nx + X]:
                    cells.append(l * b.N + Y * b.nx + X)
        return cells

    def astar(self, starts, goal_mask, max_states=4_000_000, h_weight=1.0):
        from scipy.ndimage import distance_transform_edt
        nx, ny, N, step = self.nx, self.ny, self.N, self.step
        free = self.free
        viaok = self.viaok
        g2d = goal_mask.reshape(NL, ny, nx).any(axis=0)
        if not g2d.any():
            return None, 'no_goal'
        # admissible heuristic: chebyshev distance to the nearest goal cell (any layer)
        edt = distance_transform_edt(~g2d)
        heur = (edt * step).ravel()
        closed = np.zeros(NL * N, np.bool_)
        g = {}
        parent = {}
        heap = []
        for s in starts:
            if s in g:
                continue
            g[s] = 0.0
            l, idx = divmod(s, N)
            heapq.heappush(heap, (heur[idx] * h_weight, 0.0, s, -1))
        states = 0
        dirs = ((1, 0), (-1, 0), (0, 1), (0, -1),
                (1, 1), (1, -1), (-1, 1), (-1, -1))
        step_d = step * SQ2
        while heap:
            f, gc, node, d = heapq.heappop(heap)
            if closed[node]:
                continue
            closed[node] = True
            states += 1
            if states > max_states:
                return None, 'budget'
            if goal_mask[node]:
                path = [node]
                cur = node
                while cur in parent:
                    cur = parent[cur]
                    path.append(cur)
                path.reverse()
                return path, 'ok'
            l, idx = divmod(node, N)
            iy, ix = divmod(idx, nx)
            base = l * N
            row = iy * nx
            # 4 orthogonal
            for dx, dy, di in ((1, 0, 0), (-1, 0, 1), (0, 1, 2), (0, -1, 3)):
                X, Y = ix + dx, iy + dy
                if X < 0 or Y < 0 or X >= nx or Y >= ny:
                    continue
                n = base + Y * nx + X
                if closed[n] or not free[n]:
                    continue
                add = step
                if d >= 0 and d != di:
                    add += TURN_COST
                if LAYER_PREF[l] == 1 and dy:
                    add += DIR_PENALTY
                elif LAYER_PREF[l] == 2 and dx:
                    add += DIR_PENALTY
                ng = gc + add
                if ng < g.get(n, 1e18):
                    g[n] = ng
                    parent[n] = node
                    heapq.heappush(heap, (ng + h_weight * heur[Y * nx + X], ng, n, di))
            # 4 diagonal (no corner cutting)
            for dx, dy, di in ((1, 1, 4), (1, -1, 5), (-1, 1, 6), (-1, -1, 7)):
                X, Y = ix + dx, iy + dy
                if X < 0 or Y < 0 or X >= nx or Y >= ny:
                    continue
                n = base + Y * nx + X
                if closed[n] or not free[n]:
                    continue
                if not free[base + row + X] or not free[base + Y * nx + ix]:
                    continue
                add = step_d
                if d >= 0 and d != di:
                    add += TURN_COST
                if LAYER_PREF[l] == 1:
                    add += DIR_PENALTY
                elif LAYER_PREF[l] == 2:
                    add += DIR_PENALTY
                ng = gc + add
                if ng < g.get(n, 1e18):
                    g[n] = ng
                    parent[n] = node
                    heapq.heappush(heap, (ng + h_weight * heur[Y * nx + X], ng, n, di))
            # via
            if viaok[idx]:
                hh = h_weight * heur[idx]
                for l2 in range(NL):
                    if l2 == l:
                        continue
                    n = l2 * N + idx
                    if closed[n] or not free[n]:
                        continue
                    ng = gc + VIA_COST
                    if ng < g.get(n, 1e18):
                        g[n] = ng
                        parent[n] = node
                        heapq.heappush(heap, (ng + hh, ng, n, -1))
        self.last_closed = closed
        return None, 'unreachable'

    def path_to_plan(self, pts):
        b = self.b
        lines = []
        vias = []
        cur_l = pts[0] // b.N
        run = [pts[0] % b.N]
        for node in pts[1:]:
            l = node // b.N
            idx = node % b.N
            if l != cur_l:
                if len(run) >= 2:
                    for a, c in zip(run, run[1:]):
                        lines.append((cur_l, a, c))
                vias.append(idx)
                cur_l = l
                run = [idx]
            else:
                run.append(idx)
        if len(run) >= 2:
            for a, c in zip(run, run[1:]):
                lines.append((cur_l, a, c))
        out = []
        for (l, a, c) in lines:
            ay, ax = divmod(int(a), b.nx)
            cy, cx = divmod(int(c), b.nx)
            out.append((int(l), float(b.xmin + ax * b.step), float(b.ymin + ay * b.step),
                        float(b.xmin + cx * b.step), float(b.ymin + cy * b.step)))
        # merge collinear
        merged = []
        for seg in out:
            l, x1, y1, x2, y2 = seg
            if abs(x1 - x2) < 1e-9 and abs(y1 - y2) < 1e-9:
                continue
            if merged:
                pl, px1, py1, px2, py2 = merged[-1]
                if pl == l and abs(px2 - x1) < 1e-9 and abs(py2 - y1) < 1e-9:
                    v1 = (px2 - px1, py2 - py1)
                    v2 = (x2 - x1, y2 - y1)
                    if abs(v1[0] * v2[1] - v1[1] * v2[0]) < 1e-6 and v1[0] * v2[0] + v1[1] * v2[1] > 0:
                        merged[-1] = (pl, px1, py1, x2, y2)
                        continue
            merged.append(seg)
        vout = []
        for idx in vias:
            y, x = divmod(int(idx), b.nx)
            vout.append((float(b.xmin + x * b.step), float(b.ymin + y * b.step)))
        return merged, vout

    def route(self, max_states=4_000_000, h_weight=1.0):
        b = self.b
        N = b.N
        if len(self.pads) < 2:
            return True, {}
        # order pads: farthest-first chain from pads[0]
        remaining = list(self.pads[1:])
        seed = self.pads[0]
        chain = [seed]
        while remaining:
            last = chain[-1]
            nxt = min(remaining, key=lambda p: (p.x - last.x) ** 2 + (p.y - last.y) ** 2)
            remaining.remove(nxt)
            chain.append(nxt)
        # tree mask (own copper cells)
        tree = np.zeros((NL, b.ny, b.nx), bool)
        total_lines, total_vias = [], []
        for q in chain[:1]:
            for l in q.layers:
                c = b.field(q, PAD_M)
                if c:
                    ix0, ix1, iy0, iy1, D = c
                    tree[l, iy0:iy1 + 1, ix0:ix1 + 1] |= (D < PAD_M)
        tree &= self.free_np
        for k in range(1, len(chain)):
            goal = tree.reshape(-1)
            starts = self.own_cells(chain[k])
            if not starts:
                return False, {'why': 'start_blocked', 'pad': chain[k].des}
            t0 = time.time()
            path, why = self.astar(starts, goal, max_states=max_states, h_weight=h_weight)
            if path is None:
                return False, {'why': why, 'pad': chain[k].des,
                               'pairs': '%s.%s' % (chain[k].des, chain[k].pin), 'sec': round(time.time() - t0, 1)}
            lines, vias = self.path_to_plan(path)
            total_lines.extend(lines)
            total_vias.extend(vias)
            # add path cells to tree
            for node in path:
                l = node // N
                idx = node % N
                y, x = divmod(idx, b.nx)
                tree[l, y, x] = True
            for l in chain[k].layers:
                c = b.field(chain[k], PAD_M)
                if c:
                    ix0, ix1, iy0, iy1, D = c
                    tree[l, iy0:iy1 + 1, ix0:ix1 + 1] |= (D < PAD_M)
            tree &= self.free_np
        return True, {'lines': total_lines, 'vias': total_vias}
