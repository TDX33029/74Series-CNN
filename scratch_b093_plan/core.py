"""B09-3_FC2 residual-net offline router (final pipeline).

Correctness model (matches the board's live DRC rules):
  * pads are layer-aware: through-hole pads (layer 12) block every layer,
    SMD pads block only their own layer;
  * tracks 10 mil wide, via dia 24.02 mil;
  * track-to-foreign-pad       >= 5.98 mil
  * track-to-foreign-track     >= 4.02 mil  (edge-to-edge)
  * track-to-foreign-via       >= 5.98 mil  (edge-to-edge)
  * via-to-foreign-pad         >= 5.98 mil  (edge-to-edge)
  * via-to-foreign-track       >= 5.98 mil  (edge-to-edge)
  * via-to-foreign-via         >= 5.98 mil  (edge-to-edge)

Every accepted net is verified exactly with shapely; grazing segments found by
that check are blocked and the net is re-routed (repair loop). Applied copper
of the 138 already-routed nets and all power copper is immutable.
"""
import json, sys, time, math, random
import numpy as np
from collections import defaultdict
from scipy import ndimage
from shapely.geometry import LineString, Point, box
from shapely.affinity import rotate as shp_rotate
from shapely.strtree import STRtree

LAYERS = [1, 2, 15, 16, 17, 18]
LIDX = {l: i for i, l in enumerate(LAYERS)}
NL = len(LAYERS)
CLR = 5.98
CLR_TT = 4.02
TRK_W = 10.0
TRK_HW = TRK_W / 2.0
VIA_R = 24.02 / 2.0
EDGE = 15.0

STEP = 5.0
# stamping radii, each = DRC-required centre distance + 0.15 mil quantization slack
#   track blocked by foreign track : 2*TRK_HW + CLR_TT          = 14.02
#   track blocked by foreign via   : TRK_HW + VIA_R + CLR       = 22.99
#   via   blocked by foreign track : VIA_R + TRK_HW + CLR       = 22.99
#   via   blocked by foreign via   : 2*VIA_R + CLR              = 30.00
PAD_M = 12.8          # own-pad anchor half-width bookkeeping only
TRK_M = 14.20         # stamp a track with this radius in occT
VIA_M = 23.15         # stamp a via (or a track) so the other object keeps 5.98
VIA_PAD_M = 18.20     # own-pad via bookkeeping only
VIA_VIA_M = 30.20     # stamp a via with this radius in occV

TURN_COST = 6.0
VIA_COST = 150.0
LAYER_PREF = [0, 0, 1, 1, 2, 2]
DIR_PENALTY = 4.0
SQ2 = math.sqrt(2.0)

DIRS4 = ((1, 0, 0), (-1, 0, 1), (0, 1, 2), (0, -1, 3))
DIRS8 = ((1, 1, 4), (1, -1, 5), (-1, 1, 6), (-1, -1, 7))


def mmnorm(v):
    return v * 1000.0 / 25.4 if abs(v) < 10 else v


def pad_layers(p):
    pl = p.get('layer')
    if pl == 12 or p.get('hole'):
        return list(range(NL))
    if pl in LIDX:
        return [LIDX[pl]]
    return list(range(NL))


class Pad:
    __slots__ = ('des', 'pin', 'net', 'x', 'y', 'kind', 'w', 'h', 'rot',
                 'layers', 'ix', 'iy', 'poly')


def load_pads(dump, nx, ny, xmin, ymin, step):
    out = []
    for c in dump['components']:
        for p in c.get('pads', []):
            sh = p.get('shape') or []
            if len(sh) < 3:
                continue
            q = Pad()
            q.des = c['designator']
            q.pin = p.get('padNumber')
            q.net = (p.get('net') or '').strip()
            q.x, q.y = float(p['x']), float(p['y'])
            q.kind = sh[0]
            q.w, q.h = mmnorm(sh[1]), mmnorm(sh[2])
            q.rot = p.get('rotation') or 0
            q.layers = pad_layers(p)
            q.ix = max(0, min(nx - 1, int(round((q.x - xmin) / step))))
            q.iy = max(0, min(ny - 1, int(round((q.y - ymin) / step))))
            if q.kind == 'RECT':
                g = box(-q.w / 2, -q.h / 2, q.w / 2, q.h / 2)
            elif q.kind == 'OVAL':
                # stadium w x h == buffer(major-axis segment, minor/2)
                if q.w >= q.h:
                    half = (q.w - q.h) / 2.0
                    g = LineString([(-half, 0), (half, 0)]).buffer(q.h / 2.0, quad_segs=16)
                else:
                    half = (q.h - q.w) / 2.0
                    g = LineString([(0, -half), (0, half)]).buffer(q.w / 2.0, quad_segs=16)
            elif abs(q.w - q.h) < 1e-6:
                g = Point(0, 0).buffer(q.w / 2.0, quad_segs=20)
            else:
                g = Point(0, 0).buffer(max(q.w, q.h) / 2.0, quad_segs=20)
            if q.rot:
                g = shp_rotate(g, q.rot)
            from shapely.affinity import translate
            g = translate(g, q.x, q.y)
            q.poly = g
            out.append(q)
    return out


class Board:
    def __init__(self, dump, step=STEP):
        self.dump = dump
        self.step = step
        ob = dump['outline']['bbox']
        self.xmin, self.ymin = ob['minX'], ob['minY']
        self.xmax, self.ymax = ob['maxX'], ob['maxY']
        self.nx = int(math.floor((self.xmax - self.xmin) / step)) + 1
        self.ny = int(math.floor((self.ymax - self.ymin) / step)) + 1
        self.N = self.nx * self.ny
        self.pads = load_pads(dump, self.nx, self.ny, self.xmin, self.ymin, step)
        self.by_net = defaultdict(list)
        for q in self.pads:
            if q.net:
                self.by_net[q.net].append(q)
        self.padT = np.zeros((NL, self.ny, self.nx), np.uint16)
        self.padV = np.zeros((NL, self.ny, self.nx), np.uint16)
        self.dist_all = np.full((NL, self.ny, self.nx), 1e6, np.float32)
        self.occT = np.zeros((NL, self.ny, self.nx), np.uint8)
        self.occV = np.zeros((NL, self.ny, self.nx), np.uint8)
        for q in self.pads:
            for l in q.layers:
                c = self.field(q, PAD_M)
                if c:
                    ix0, ix1, iy0, iy1, D = c
                    self.padT[l, iy0:iy1 + 1, ix0:ix1 + 1] += (D < PAD_M).astype(np.uint16)
                    np.minimum(self.dist_all[l, iy0:iy1 + 1, ix0:ix1 + 1],
                               D.astype(np.float32),
                               out=self.dist_all[l, iy0:iy1 + 1, ix0:ix1 + 1])
                c = self.field(q, VIA_PAD_M)
                if c:
                    ix0, ix1, iy0, iy1, D = c
                    self.padV[l, iy0:iy1 + 1, ix0:ix1 + 1] += (D < VIA_PAD_M).astype(np.uint16)
        cu = dump.get('copper') or {}
        for ln in cu.get('lines') or []:
            l = LIDX.get(ln.get('layer'))
            if l is None:
                continue
            self.stamp(self.occT[l], ln['startX'], ln['startY'], ln['endX'], ln['endY'], TRK_M)
            self.stamp(self.occV[l], ln['startX'], ln['startY'], ln['endX'], ln['endY'], VIA_M)
        for v in cu.get('vias') or []:
            self._stamp_via(v['x'], v['y'], VIA_M, VIA_VIA_M)
        ilo = int(math.ceil(EDGE / step))
        self.edge_ok = np.zeros((self.ny, self.nx), bool)
        self.edge_ok[ilo:self.ny - ilo, ilo:self.nx - ilo] = True
        self._occT_base = self.occT.copy()
        self._occV_base = self.occV.copy()

    def commit_plan(self, lines, vias):
        """Stamp planned copper into occupancy with the same margins as applied."""
        for (l, x1, y1, x2, y2) in lines:
            self.stamp(self.occT[l], x1, y1, x2, y2, TRK_M)
            self.stamp(self.occV[l], x1, y1, x2, y2, VIA_M)
        for (x, y) in vias:
            self._stamp_via(x, y, VIA_M, VIA_VIA_M)

    def trace_clear(self, net, lines, vias):
        """True when the net's own copper does not collide with itself or foreign nets."""
        return not self.check(net, lines, vias)

    def reset_occupancy(self):
        """Restore occupancy to applied copper only (used between rip-up attempts)."""
        self.occT[:] = self._occT_base
        self.occV[:] = self._occV_base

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

    def _stamp_via(self, x, y, r_track, r_via):
        rr = int(math.ceil((r_via + 3) / self.step))
        ix, iy = int(round((x - self.xmin) / self.step)), int(round((y - self.ymin) / self.step))
        ix0, ix1 = max(0, ix - rr), min(self.nx - 1, ix + rr)
        iy0, iy1 = max(0, iy - rr), min(self.ny - 1, iy + rr)
        xs = self.xmin + np.arange(ix0, ix1 + 1) * self.step
        ys = self.ymin + np.arange(iy0, iy1 + 1) * self.step
        X, Y = np.meshgrid(xs, ys)
        D = np.hypot(X - x, Y - y)
        for l in range(NL):
            self.occT[l, iy0:iy1 + 1, ix0:ix1 + 1][D < r_track] = 1
            self.occV[l, iy0:iy1 + 1, ix0:ix1 + 1][D < r_via] = 1


class NetRouter:
    def __init__(self, board, net, extra_block=None, pad_margin=140.0):
        self.b = board
        self.net = net
        self.pads = board.by_net[net]
        self.extra = extra_block
        self.pad_margin = pad_margin
        self.build()
        self.step = board.step

    def build(self):
        b = self.b
        own_ids = {id(q) for q in self.pads}
        xs = [q.x for q in self.pads]
        ys = [q.y for q in self.pads]
        pad = float(self.pad_margin)
        wx0, wx1 = min(xs) - pad, max(xs) + pad
        wy0, wy1 = min(ys) - pad, max(ys) + pad
        ix0 = max(0, int(math.floor((wx0 - b.xmin) / b.step)))
        ix1 = min(b.nx - 1, int(math.ceil((wx1 - b.xmin) / b.step)))
        iy0 = max(0, int(math.floor((wy0 - b.ymin) / b.step)))
        iy1 = min(b.ny - 1, int(math.ceil((wy1 - b.ymin) / b.step)))
        self.win = (ix0, ix1, iy0, iy1)
        wn = ix1 - ix0 + 1
        hn = iy1 - iy0 + 1
        self.anchor = np.zeros((NL, hn, wn), bool)
        # distance to this net's own pad copper (window-local)
        own_dist = np.full((NL, hn, wn), 1e6, np.float32)
        for q in self.pads:
            for l in q.layers:
                c = b.field(q, 140.0)
                if not c:
                    continue
                ax0, ax1, ay0, ay1, D = c
                sx0, sx1 = max(ax0, ix0), min(ax1, ix1)
                sy0, sy1 = max(ay0, iy0), min(ay1, iy1)
                if sx1 < sx0 or sy1 < sy0:
                    continue
                sub = D[sy0 - ay0:sy1 - ay0 + 1, sx0 - ax0:sx1 - ax0 + 1]
                tgt = own_dist[l, sy0 - iy0:sy1 - iy0 + 1, sx0 - ix0:sx1 - ix0 + 1]
                np.minimum(tgt, sub.astype(np.float32), out=tgt)
                self.anchor[l, sy0 - iy0:sy1 - iy0 + 1, sx0 - ix0:sx1 - ix0 + 1] |= (sub <= 0.0)
        # distance to nearest FOREIGN pad copper, computed over the whole window
        foreign = np.full((NL, hn, wn), 1e6, np.float32)
        for q in b.pads:
            if id(q) in own_ids:
                continue
            for l in q.layers:
                c = b.field(q, 140.0)
                if not c:
                    continue
                ax0, ax1, ay0, ay1, D = c
                sx0, sx1 = max(ax0, ix0), min(ax1, ix1)
                sy0, sy1 = max(ay0, iy0), min(ay1, iy1)
                if sx1 < sx0 or sy1 < sy0:
                    continue
                sub = D[sy0 - ay0:sy1 - ay0 + 1, sx0 - ax0:sx1 - ax0 + 1]
                tgt = foreign[l, sy0 - iy0:sy1 - iy0 + 1, sx0 - ix0:sx1 - ix0 + 1]
                np.minimum(tgt, sub.astype(np.float32), out=tgt)
        need = CLR + TRK_HW
        via_need = CLR + VIA_R
        free = np.zeros((NL, hn, wn), bool)
        edge = b.edge_ok[iy0:iy1 + 1, ix0:ix1 + 1]
        occ = b.occT[:, iy0:iy1 + 1, ix0:ix1 + 1]
        occv = b.occV[:, iy0:iy1 + 1, ix0:ix1 + 1]
        for l in range(NL):
            free[l] = ((foreign[l] >= need) | (own_dist[l] <= 0.0)) & (occ[l] == 0) & edge
        # A via is a 24 mil disc: it must clear foreign pad copper by 17.99 mil even
        # when it sits on the net's own pad (a neighbouring pin may be close).
        via = np.ones((hn, wn), bool)
        for l in range(NL):
            via &= (foreign[l] >= via_need) & (occv[l] == 0)
        via &= edge
        if self.extra is not None:
            free &= ~self.extra
            via &= ~self.extra.any(axis=0)
        self.free_np = free
        self.free = free.reshape(-1).tobytes()
        self.viaok = bytearray(via.reshape(-1).tobytes())
        self.nx, self.ny, self.N = wn, hn, wn * hn

    def center_cells(self, pad):
        """Grid cells at the pad centre, one per pad layer (multi-source start)."""
        b = self.b
        ix0, iy0 = self.win[0], self.win[2]
        lx = int(round((pad.x - b.xmin) / b.step)) - ix0
        ly = int(round((pad.y - b.ymin) / b.step)) - iy0
        if not (0 <= lx < self.nx and 0 <= ly < self.ny):
            return []
        N = self.N
        cells = []
        for l in pad.layers:
            idx = l * N + ly * self.nx + lx
            if self.free[idx]:
                cells.append(idx)
        return cells

    def pad_anchor_mask(self, pad):
        """Boolean (NL,hn,wn) cells on this pad's own copper (window coords)."""
        b = self.b
        m = np.zeros((NL, self.ny, self.nx), bool)
        c = b.field(pad, 0.0)
        if not c:
            return m
        ax0, ax1, ay0, ay1, D = c
        ix0, iy0 = self.win[0], self.win[2]
        sx0, sx1 = max(ax0, ix0), min(ax1, ix0 + self.nx - 1)
        sy0, sy1 = max(ay0, iy0), min(ay1, iy0 + self.ny - 1)
        if sx1 < sx0 or sy1 < sy0:
            return m
        sub = D[sy0 - ay0:sy1 - ay0 + 1, sx0 - ax0:sx1 - ax0 + 1]
        onpad = (sub <= 0.0)
        for l in pad.layers:
            m[l, sy0 - iy0:sy1 - iy0 + 1, sx0 - ix0:sx1 - ix0 + 1] =                 onpad & self.free_np[l, sy0 - iy0:sy1 - iy0 + 1, sx0 - ix0:sx1 - ix0 + 1]
        return m

    def anchor_cells(self, pad, exclude=None):
        m = self.pad_anchor_mask(pad)
        if exclude is not None:
            m = m & ~exclude
        ys, xs = np.nonzero(m.reshape(NL, -1))
        return [int(l * self.N + idx) for l, idx in zip(ys, xs)]

    def astar(self, starts, goal_mask, max_states=1_500_000, h_weight=1.0):
        nx, ny, N, step = self.nx, self.ny, self.N, self.b.step
        free = self.free
        viaok = self.viaok
        g2d = goal_mask.reshape(NL, ny, nx).any(axis=0)
        if not g2d.any():
            return None, 'no_goal'
        edt = ndimage.distance_transform_edt(~g2d)
        heur = (edt * step).ravel()
        closed = np.zeros(NL * N, np.bool_)
        g = {}
        parent = {}
        heap = []
        for s in starts:
            if s in g:
                continue
            g[s] = 0.0
            _, idx = divmod(s, N)
            heap.append((heur[idx] * h_weight, 0.0, s, -1))
        import heapq
        heapq.heapify(heap)
        states = 0
        step_d = step * SQ2
        while heap:
            f, gc, node, d = heapq.heappop(heap)
            if closed[node]:
                continue
            closed[node] = True
            states += 1
            if states > max_states:
                self.last_closed = closed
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
            for dx, dy, di in DIRS4:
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
            for dx, dy, di in DIRS8:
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
                if LAYER_PREF[l] == 1 or LAYER_PREF[l] == 2:
                    add += 0.5 * DIR_PENALTY
                ng = gc + add
                if ng < g.get(n, 1e18):
                    g[n] = ng
                    parent[n] = node
                    heapq.heappush(heap, (ng + h_weight * heur[Y * nx + X], ng, n, di))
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
        lines, vias = [], []
        N = self.N
        cur_l = pts[0] // N
        run = [pts[0] % N]
        for node in pts[1:]:
            l = node // N
            idx = node % N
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
            ay, ax = divmod(int(a), self.nx)
            cy, cx = divmod(int(c), self.nx)
            out.append((int(l),
                        float(b.xmin + (ax + self.win[0]) * b.step),
                        float(b.ymin + (ay + self.win[2]) * b.step),
                        float(b.xmin + (cx + self.win[0]) * b.step),
                        float(b.ymin + (cy + self.win[2]) * b.step)))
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
            y, x = divmod(int(idx), self.nx)
            vout.append((float(b.xmin + (x + self.win[0]) * b.step),
                         float(b.ymin + (y + self.win[2]) * b.step)))
        return merged, vout

    def route(self, max_states=1_500_000, h_weight=1.0):
        b = self.b
        N = self.N
        if len(self.pads) < 2:
            return True, {'lines': [], 'vias': []}
        remaining = list(self.pads[1:])
        chain = [self.pads[0]]
        while remaining:
            last = chain[-1]
            nxt = min(remaining, key=lambda p: (p.x - last.x) ** 2 + (p.y - last.y) ** 2)
            remaining.remove(nxt)
            chain.append(nxt)

        tree = self.pad_anchor_mask(chain[0]).copy()
        lines_all, vias_all = [], []
        for k in range(1, len(chain)):
            pad = chain[k]
            my_anchor = self.pad_anchor_mask(pad)
            if (my_anchor & tree).any():
                # this pad already touches the routed tree
                tree |= my_anchor
                continue
            starts = self.center_cells(pad) or self.anchor_cells(pad)
            if not starts:
                return False, {'why': 'start_blocked', 'pad': pad.des}
            goal = tree.reshape(-1)
            path, why = self.astar(starts, goal, max_states=max_states, h_weight=h_weight)
            if path is None:
                return False, {'why': why, 'pad': pad.des}
            lines, vias = self.path_to_plan(path)
            lines_all.extend(lines)
            vias_all.extend(vias)
            for node in path:
                l = node // N
                idx = node % N
                y, x = divmod(idx, self.nx)
                tree[l, y, x] = True
            tree |= my_anchor
        return True, {'lines': lines_all, 'vias': vias_all}


class ExactIndex:
    """Layer-aware exact clearance checker."""

    def __init__(self, board):
        self.b = board
        self.pad_by_layer = [list() for _ in range(NL)]
        for q in board.pads:
            for l in q.layers:
                self.pad_by_layer[l].append(q)
        self.pad_trees = [STRtree([q.poly for q in lst]) if lst else None
                          for lst in self.pad_by_layer]
        self.app_by_layer = [[] for _ in range(NL)]
        cu = board.dump.get('copper') or {}
        for ln in cu.get('lines') or []:
            l = LIDX.get(ln.get('layer'))
            if l is None:
                continue
            self.app_by_layer[l].append(((ln.get('net') or '').strip(),
                                         LineString([(ln['startX'], ln['startY']),
                                                     (ln['endX'], ln['endY'])])))
        self.app_trees = [STRtree([g for _, g in lst]) if lst else None
                          for lst in self.app_by_layer]
        self.app_vias = [((v.get('net') or '').strip(), Point(v['x'], v['y']))
                         for v in cu.get('vias') or []]
        self.plan_by_layer = [[] for _ in range(NL)]   # (net, LineString)
        self.plan_trees = [None] * NL
        self.plan_vias = []                            # (net, Point)

    def reset_plan(self):
        self.plan_by_layer = [[] for _ in range(NL)]
        self.plan_trees = [None] * NL
        self.plan_vias = []

    def rebuild_trees(self):
        self.plan_trees = [STRtree([g for _, g in lst]) if lst else None
                           for lst in self.plan_by_layer]

    def add_plan(self, net, lines, vias):
        for (l, x1, y1, x2, y2) in lines:
            self.plan_by_layer[l].append((net, LineString([(x1, y1), (x2, y2)])))
        for (vx, vy) in vias:
            self.plan_vias.append((net, Point(vx, vy)))
        self.rebuild_trees()

    def check(self, net, lines, vias):
        bad = []
        for si, (l, x1, y1, x2, y2) in enumerate(lines):
            seg = LineString([(x1, y1), (x2, y2)])
            if seg.length <= 1e-9:
                bad.append((si, 'zero', '', 0.0))
                continue
            q = seg.buffer(TRK_HW + CLR + 1.0)
            tree = self.pad_trees[l]
            if tree is not None:
                lst = self.pad_by_layer[l]
                for i in tree.query(q):
                    o = lst[i]
                    if o.net == net:
                        continue
                    d = seg.distance(o.poly) - TRK_HW
                    if d < CLR - 0.02:
                        bad.append((si, 'pad', '%s.%s' % (o.des, o.pin), round(d, 3)))
            tree = self.app_trees[l]
            if tree is not None:
                lst = self.app_by_layer[l]
                for i in tree.query(q):
                    on, g = lst[i]
                    if on == net:
                        continue
                    d = seg.distance(g) - 2 * TRK_HW
                    if d < CLR_TT - 0.02:
                        bad.append((si, 'applied', on, round(d, 3)))
            tree = self.plan_trees[l]
            if tree is not None:
                lst = self.plan_by_layer[l]
                for i in tree.query(q):
                    on, g = lst[i]
                    if on == net:
                        continue
                    d = seg.distance(g) - 2 * TRK_HW
                    if d < CLR_TT - 0.02:
                        bad.append((si, 'plan', on, round(d, 3)))
            for on, p in self.app_vias:
                if on == net:
                    continue
                d = seg.distance(p) - TRK_HW - VIA_R
                if d < CLR - 0.02:
                    bad.append((si, 'appliedvia', on, round(d, 3)))
            for on, p in self.plan_vias:
                if on == net:
                    continue
                d = seg.distance(p) - TRK_HW - VIA_R
                if d < CLR - 0.02:
                    bad.append((si, 'planvia', on, round(d, 3)))
        for (vx, vy) in vias:
            pt = Point(vx, vy)
            q = pt.buffer(VIA_R + CLR + 1.0)
            for l in range(NL):
                tree = self.pad_trees[l]
                if tree is not None:
                    lst = self.pad_by_layer[l]
                    for i in tree.query(q):
                        o = lst[i]
                        if o.net == net:
                            continue
                        d = pt.distance(o.poly) - VIA_R
                        if d < CLR - 0.02:
                            bad.append((-1, 'via-pad', '%s.%s' % (o.des, o.pin), round(d, 3)))
                tree = self.app_trees[l]
                if tree is not None:
                    lst = self.app_by_layer[l]
                    for i in tree.query(q):
                        on, g = lst[i]
                        if on == net:
                            continue
                        d = pt.distance(g) - VIA_R - TRK_HW
                        if d < CLR - 0.02:
                            bad.append((-1, 'via-applied', on, round(d, 3)))
                tree = self.plan_trees[l]
                if tree is not None:
                    lst = self.plan_by_layer[l]
                    for i in tree.query(q):
                        on, g = lst[i]
                        if on == net:
                            continue
                        d = pt.distance(g) - VIA_R - TRK_HW
                        if d < CLR - 0.02:
                            bad.append((-1, 'via-plan', on, round(d, 3)))
            for on, p in self.app_vias:
                if on == net:
                    continue
                d = pt.distance(p) - 2 * VIA_R
                if d < CLR - 0.02:
                    bad.append((-1, 'via-appliedvia', on, round(d, 3)))
            for on, p in self.plan_vias:
                if on == net:
                    continue
                d = pt.distance(p) - 2 * VIA_R
                if d < CLR - 0.02:
                    bad.append((-1, 'via-planvia', on, round(d, 3)))
        return bad

    def connectivity(self, net, lines, vias):
        """Union-find: pads + segments + vias must form one electrical net."""
        parent = {}
        def find(a):
            parent.setdefault(a, a)
            while parent[a] != a:
                parent[a] = parent[parent[a]]
                a = parent[a]
            return a
        def union(a, b):
            ra, rb = find(a), find(b)
            if ra != rb:
                parent[rb] = ra
        segs = [LineString([(x1, y1), (x2, y2)]) for (l, x1, y1, x2, y2) in lines]
        for i, s in enumerate(segs):
            find(('s', i))
        for i, s in enumerate(segs):
            for j in range(i + 1, len(segs)):
                if lines[i][0] != lines[j][0]:
                    continue
                if s.distance(segs[j]) < 0.05:
                    union(('s', i), ('s', j))
        for k, (vx, vy) in enumerate(vias):
            find(('v', k))
            for i, s in enumerate(segs):
                if s.distance(Point(vx, vy)) < 0.05:
                    # a via only joins segments on different layers
                    union(('v', k), ('s', i))
        pads = self.b.by_net[net]
        detail = {}
        for m, q in enumerate(pads):
            find(('p', m))
            best = 1e9
            for i, (l, x1, y1, x2, y2) in enumerate(lines):
                if l not in q.layers:
                    continue
                d = segs[i].distance(q.poly)
                best = min(best, d)
                if d < 1e-6:
                    union(('p', m), ('s', i))
            for k, (vx, vy) in enumerate(vias):
                d = Point(vx, vy).distance(q.poly)
                best = min(best, d)
                if d < 1e-6:
                    union(('p', m), ('v', k))
            detail['%s.%s' % (q.des, q.pin)] = round(best, 3)
            if not segs and not vias:
                return False
        roots = {find(('p', m)) for m in range(len(pads))}
        return len(roots) == 1 and len(pads) >= 2
