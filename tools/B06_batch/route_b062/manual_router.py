#!/usr/bin/env python3
"""B06-2_CONV2 offline 6-layer manual router.

Reads a PCB dump (components + pads), routes signal nets with an A* maze router
on a 5 mil grid, 8 directions (H/V/45) + layer changes through vias, respecting
pad/track/via clearance from live design rules. Emits a plan-apply JSON plan
(mil, y-up, plan layer indices) plus a preview SVG and routing statistics.

No editor access. No EasyEDA autorouter.
"""
import argparse
import heapq
import json
import math
import os
import sys
import time
from collections import defaultdict

STEP = 5.0
TRACK_W = 10.0
CLR = 6.0
TRACK_HALF = TRACK_W / 2
PAD_MARGIN = CLR + TRACK_HALF          # track centre >= pad edge + 11 mil
TRACK_CLEAR = TRACK_W + CLR            # centre-to-centre >= 16 mil
VIA_D = 24.0
VIA_R = VIA_D / 2
VIA_PAD_MARGIN = CLR + VIA_R           # via centre >= pad edge + 18 mil
VIA_TRACK_CLEAR = VIA_R + TRACK_HALF + CLR   # 23 mil
VIA_VIA_CLEAR = VIA_D + CLR            # 30 mil
EDGE_TRACK = 15.0
EDGE_VIA = 22.0
TURN_COST = 4.0
VIA_COST = 150.0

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
        if kind == 'RECT':
            self.rmin = min(w, h) / 2.0
        else:
            self.rmin = min(w, h) / 2.0


def dist_pad(px, py, pad):
    """Signed distance from point to pad copper (<=0 inside)."""
    dx = px - pad.x
    dy = py - pad.y
    if pad.rot:
        c = math.cos(math.radians(-pad.rot))
        s = math.sin(math.radians(-pad.rot))
        lx = dx * c - dy * s
        ly = dx * s + dy * c
    else:
        lx, ly = dx, dy
    if pad.kind == 'RECT':
        hx, hy = pad.w / 2.0, pad.h / 2.0
        qx = abs(lx) - hx
        qy = abs(ly) - hy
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
    # ELLIPSE: all instances are circles; fall back to conservative max radius
    if abs(pad.w - pad.h) < 1e-6:
        return math.hypot(lx, ly) - pad.w / 2.0
    return math.hypot(lx, ly) - max(pad.w, pad.h) / 2.0


def seg_point_dist(x1, y1, x2, y2, px, py):
    dx = x2 - x1
    dy = y2 - y1
    l2 = dx * dx + dy * dy
    if l2 <= 1e-12:
        return math.hypot(px - x1, py - y1)
    t = ((px - x1) * dx + (py - y1) * dy) / l2
    t = 0.0 if t < 0 else (1.0 if t > 1 else t)
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def seg_seg_dist(a, b):
    x1, y1, x2, y2 = a
    x3, y3, x4, y4 = b
    d1 = _cross(x3, y3, x4, y4, x1, y1)
    d2 = _cross(x3, y3, x4, y4, x2, y2)
    d3 = _cross(x1, y1, x2, y2, x3, y3)
    d4 = _cross(x1, y1, x2, y2, x4, y4)
    if ((d1 > 0 > d2) or (d1 < 0 < d2)) and ((d3 > 0 > d4) or (d3 < 0 < d4)):
        return 0.0
    return min(seg_point_dist(x1, y1, x2, y2, x3, y3),
               seg_point_dist(x1, y1, x2, y2, x4, y4),
               seg_point_dist(x3, y3, x4, y4, x1, y1),
               seg_point_dist(x3, y3, x4, y4, x2, y2))


def _cross(ax, ay, bx, by, cx, cy):
    return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)


class Router:
    def __init__(self, dump, verbose=True):
        self.verbose = verbose
        self.dump = dump
        self.LAYERS = [1, 2, 15, 16, 17, 18]
        self.NL = len(self.LAYERS)
        ob = dump['outline']['bbox']
        self.xmin, self.ymin = ob['minX'], ob['minY']
        self.xmax, self.ymax = ob['maxX'], ob['maxY']
        self.nx = int(math.floor((self.xmax - self.xmin) / STEP)) + 1
        self.ny = int(math.floor((self.ymax - self.ymin) / STEP)) + 1
        self.N = self.nx * self.ny

        self.pads = []
        self.nets = defaultdict(list)
        self.comps = {}
        for c in dump['components']:
            self.comps[c['designator']] = c
            for p in c.get('pads', []):
                net = (p.get('net') or '').strip()
                sh = p.get('shape') or []
                if len(sh) < 3:
                    continue
                kind = sh[0]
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
                          p['x'], p['y'], kind, w, h, rot, layers)
                self.pads.append(pad)
                if net:
                    self.nets[net].append(pad)
        self._snap_pads()

        # committed copper: per layer list of (x1,y1,x2,y2,net) and via list
        self.segs = [[] for _ in range(self.NL)]
        self.vias = []
        self.plan = {}   # net -> {'lines':[], 'vias':[]}
        self.stats = {'nets': 0, 'failed': [], 'tracks': 0, 'vias': 0, 'length': 0.0}

        self._build_pad_buckets()
        self._seg_buckets_init()

    # ---------- grid helpers ----------
    def gx(self, ix):
        return self.xmin + ix * STEP

    def gy(self, iy):
        return self.ymin + iy * STEP

    def snap(self, x, y):
        ix = int(round((x - self.xmin) / STEP))
        iy = int(round((y - self.ymin) / STEP))
        ix = max(0, min(self.nx - 1, ix))
        iy = max(0, min(self.ny - 1, iy))
        return ix, iy

    def _snap_pads(self):
        for p in self.pads:
            p.ix, p.iy = self.snap(p.x, p.y)

    def _build_pad_buckets(self):
        self.B = 100.0
        self.pad_buckets = [defaultdict(list) for _ in range(self.NL)]
        for p in self.pads:
            bx = int(math.floor(p.x / self.B))
            by = int(math.floor(p.y / self.B))
            for l in p.layers:
                self.pad_buckets[l][(bx, by)].append(p)

    def nearby_pads(self, layer, x0, y0, x1, y1, margin):
        b = self.B
        bx0 = int(math.floor((min(x0, x1) - margin) / b))
        bx1 = int(math.floor((max(x0, x1) + margin) / b))
        by0 = int(math.floor((min(y0, y1) - margin) / b))
        by1 = int(math.floor((max(y0, y1) + margin) / b))
        seen = set()
        d = self.pad_buckets[layer]
        for bx in range(bx0, bx1 + 1):
            for by in range(by0, by1 + 1):
                for p in d.get((bx, by), ()):
                    if id(p) not in seen:
                        seen.add(id(p))
                        yield p

    # ---------- clearance ----------
    def edge_ok(self, x, y, margin):
        return (x >= self.xmin + margin and x <= self.xmax - margin and
                y >= self.ymin + margin and y <= self.ymax - margin)

    def seg_clear(self, x1, y1, x2, y2, net, layer):
        if not (self.edge_ok(x1, y1, EDGE_TRACK) and self.edge_ok(x2, y2, EDGE_TRACK)):
            return False
        # pads
        for p in self.nearby_pads(layer, x1, y1, x2, y2, 60.0):
            if p.net == net:
                continue
            if seg_point_dist(x1, y1, x2, y2, p.x, p.y) - (p.w + p.h) / 4.0 < PAD_MARGIN:
                # exact check at samples (cheap, catches non-circular pad closeness)
                for t in (0.0, 0.25, 0.5, 0.75, 1.0):
                    px = x1 + (x2 - x1) * t
                    py = y1 + (y2 - y1) * t
                    if dist_pad(px, py, p) < PAD_MARGIN:
                        return False
        # committed tracks on this layer
        b = self.B
        bx0 = int(math.floor((min(x1, x2) - TRACK_CLEAR) / b))
        bx1 = int(math.floor((max(x1, x2) + TRACK_CLEAR) / b))
        by0 = int(math.floor((min(y1, y2) - TRACK_CLEAR) / b))
        by1 = int(math.floor((max(y1, y2) + TRACK_CLEAR) / b))
        for bx in range(bx0, bx1 + 1):
            for by in range(by0, by1 + 1):
                for (sx1, sy1, sx2, sy2, snet) in self.seg_buckets[layer].get((bx, by), ()):
                    if snet == net:
                        continue
                    if seg_seg_dist((x1, y1, x2, y2), (sx1, sy1, sx2, sy2)) < TRACK_CLEAR:
                        return False
        # vias (all layers)
        for (vx, vy, vnet, vl) in self.nearby_vias(x1, y1, x2, y2, VIA_TRACK_CLEAR):
            if vnet == net:
                continue
            if seg_point_dist(x1, y1, x2, y2, vx, vy) < VIA_TRACK_CLEAR:
                return False
        return True

    def nearby_vias(self, x0, y0, x1, y1, margin):
        b = self.B
        bx0 = int(math.floor((min(x0, x1) - margin) / b))
        bx1 = int(math.floor((max(x0, x1) + margin) / b))
        by0 = int(math.floor((min(y0, y1) - margin) / b))
        by1 = int(math.floor((max(y0, y1) + margin) / b))
        out = []
        for bx in range(bx0, bx1 + 1):
            for by in range(by0, by1 + 1):
                out.extend(self.via_buckets.get((bx, by), ()))
        return out

    def via_ok(self, x, y, net):
        if not self.edge_ok(x, y, EDGE_VIA):
            return False
        for l in range(self.NL):
            for p in self.nearby_pads(l, x, y, x, y, 70.0):
                if p.net == net:
                    continue
                if dist_pad(x, y, p) < VIA_PAD_MARGIN:
                    return False
            b = self.B
            bx = int(math.floor(x / b))
            by = int(math.floor(y / b))
            for ddx in (-1, 0, 1):
                for ddy in (-1, 0, 1):
                    for (sx1, sy1, sx2, sy2, snet) in self.seg_buckets[l].get((bx + ddx, by + ddy), ()):
                        if snet == net:
                            continue
                        if seg_point_dist(sx1, sy1, sx2, sy2, x, y) < VIA_TRACK_CLEAR:
                            return False
        for (vx, vy, vnet, vl) in self.nearby_vias(x, y, x, y, VIA_VIA_CLEAR):
            if vnet == net:
                continue
            if math.hypot(x - vx, y - vy) < VIA_VIA_CLEAR:
                return False
        return True

    # ---------- commit ----------
    def _seg_buckets_init(self):
        self.seg_buckets = [defaultdict(list) for _ in range(self.NL)]
        self.via_buckets = defaultdict(list)

    def commit_segment(self, x1, y1, x2, y2, net, layer):
        # split into bucket-sized entries for spatial lookup
        self.segs[layer].append((x1, y1, x2, y2, net))
        b = self.B
        L = math.hypot(x2 - x1, y2 - y1)
        n = max(1, int(L / (b * 0.5)) + 1)
        keys = set()
        for i in range(n + 1):
            t = i / n
            x = x1 + (x2 - x1) * t
            y = y1 + (y2 - y1) * t
            keys.add((int(math.floor(x / b)), int(math.floor(y / b))))
        seg = (x1, y1, x2, y2, net)
        for k in keys:
            self.seg_buckets[layer][k].append(seg)

    def commit_via(self, x, y, net):
        self.vias.append((x, y, net))
        b = self.B
        k = (int(math.floor(x / b)), int(math.floor(y / b)))
        self.via_buckets[k].append((x, y, net, -1))

    # ---------- A* ----------
    def route_pair(self, net, startpad, goalpad, layer_bias=None, max_states=1500000):
        sx, sy = self.gx(startpad.ix), self.gy(startpad.iy)
        gx_, gy_ = self.gx(goalpad.ix), self.gy(goalpad.iy)
        gl = list(goalpad.layers)
        goaltest = (goalpad.ix, goalpad.iy)

        def hcost(ix, iy):
            return math.hypot(self.gx(ix) - gx_, self.gy(iy) - gy_)

        # start layer: prefer a layer the start pad exists on and goal too
        common = [l for l in startpad.layers if l in goalpad.layers]
        start_layers = common or list(startpad.layers)
        start_l = start_layers[0]

        start = (startpad.ix, startpad.iy, start_l)
        heap = [(hcost(startpad.ix, startpad.iy), 0.0, start, -1)]
        g = {start: 0.0}
        parent = {}
        pdir = {}
        closed = set()
        states = 0
        best = None
        # allow goal on any of its layers
        goal_nodes = {(goalpad.ix, goalpad.iy, l) for l in gl}
        while heap:
            f, gc, node, d = heapq.heappop(heap)
            if node in closed:
                continue
            closed.add(node)
            states += 1
            if states > max_states:
                return None, 'budget'
            ix, iy, l = node
            if node in goal_nodes:
                # reconstruct
                pts = [node]
                cur = node
                while cur in parent:
                    cur = parent[cur]
                    pts.append(cur)
                pts.reverse()
                return pts, 'ok'
            # neighbors
            x = self.gx(ix)
            y = self.gy(iy)
            for di, (dx, dy, step) in enumerate(DIRS):
                nx_ = ix + dx
                ny_ = iy + dy
                if nx_ < 0 or ny_ < 0 or nx_ >= self.nx or ny_ >= self.ny:
                    continue
                nid = (nx_, ny_, l)
                if nid in closed:
                    continue
                x2 = self.gx(nx_)
                y2 = self.gy(ny_)
                if not self.seg_clear(x, y, x2, y2, net, l):
                    continue
                add = step
                if d >= 0 and d != di:
                    add += TURN_COST
                ng = gc + add
                if ng < g.get(nid, 1e18):
                    g[nid] = ng
                    parent[nid] = node
                    pdir[nid] = di
                    heapq.heappush(heap, (ng + hcost(nx_, ny_), ng, nid, di))
            # vias
            if self.via_ok(x, y, net):
                for l2 in range(self.NL):
                    if l2 == l:
                        continue
                    nid = (ix, iy, l2)
                    if nid in closed:
                        continue
                    add = VIA_COST
                    if layer_bias:
                        add += layer_bias.get(l2, 0.0)
                    ng = gc + add
                    if ng < g.get(nid, 1e18):
                        g[nid] = ng
                        parent[nid] = node
                        pdir[nid] = -1
                        heapq.heappush(heap, (ng + hcost(ix, iy), ng, nid, -1))
        return None, 'unreachable'

    def path_to_plan(self, pts):
        """Convert node path [(ix,iy,l)...] to line list + via list."""
        lines = []
        vias = []
        cur_l = pts[0][2]
        run = [(self.gx(pts[0][0]), self.gy(pts[0][1]))]
        for (ix, iy, l) in pts[1:]:
            x, y = self.gx(ix), self.gy(iy)
            if l != cur_l:
                # close current run
                if len(run) >= 2:
                    for i in range(len(run) - 1):
                        lines.append((cur_l, run[i][0], run[i][1], run[i+1][0], run[i+1][1]))
                vias.append((x, y))
                cur_l = l
                run = [(x, y)]
            else:
                run.append((x, y))
        if len(run) >= 2:
            for i in range(len(run) - 1):
                lines.append((cur_l, run[i][0], run[i][1], run[i+1][0], run[i+1][1]))
        # merge collinear
        out = []
        for seg in lines:
            l, x1, y1, x2, y2 = seg
            if abs(x1 - x2) < 1e-9 and abs(y1 - y2) < 1e-9:
                continue
            if out:
                pl, px1, py1, px2, py2 = out[-1]
                if pl == l and abs(px2 - x1) < 1e-9 and abs(py2 - y1) < 1e-9:
                    # same direction?
                    v1 = (px2 - px1, py2 - py1)
                    v2 = (x2 - x1, y2 - y1)
                    cr = v1[0] * v2[1] - v1[1] * v2[0]
                    dt = v1[0] * v2[0] + v1[1] * v2[1]
                    if abs(cr) < 1e-6 and dt > 0:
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

    # ---------- net ordering ----------
    def net_order(self):
        groups = {'global': [], 'bus5': [], 'other_multi': [], 'two_long': [], 'local': []}
        for net, pads in self.nets.items():
            if net in ('GND', '+5V', '+VLED'):
                continue
            ps = [p for p in pads if p.net == net]
            if len(ps) < 2:
                continue
            xs = [p.x for p in ps]
            if min(xs) > 3400:
                groups['local'].append(net)
            elif len(ps) >= 6:
                groups['global'].append(net)
            elif len(ps) == 5:
                groups['bus5'].append(net)
            elif len(ps) >= 3:
                groups['other_multi'].append(net)
            else:
                span = (max(xs) - min(xs))
                groups['two_long'].append((span, net))
        groups['two_long'].sort(reverse=True)
        groups['two_long'] = [n for _, n in groups['two_long']]
        groups['bus5'].sort()
        groups['other_multi'].sort()
        groups['global'].sort()
        groups['local'].sort()
        return groups

    def chain_order(self, pads):
        if len(pads) <= 2:
            return list(pads)
        remaining = list(pads)
        # start leftmost (connector side)
        remaining.sort(key=lambda p: (p.x, p.y))
        chain = [remaining.pop(0)]
        while remaining:
            last = chain[-1]
            nxt = min(remaining, key=lambda p: (p.x - last.x) ** 2 + (p.y - last.y) ** 2)
            remaining.remove(nxt)
            chain.append(nxt)
        return chain

    def remove_net(self, net):
        """Drop all committed copper + plan for a net (used on partial failure)."""
        for l in range(self.NL):
            self.segs[l] = [s for s in self.segs[l] if s[4] != net]
        self.vias = [v for v in self.vias if v[2] != net]
        self.plan.pop(net, None)
        self._seg_buckets_init()
        for l in range(self.NL):
            for (x1, y1, x2, y2, n) in self.segs[l]:
                self.commit_segment(x1, y1, x2, y2, n, l)
        for (x, y, n) in self.vias:
            self.commit_via(x, y, n)

    def route_net(self, net, pads=None, layer_bias=None, max_states=1500000):
        pads = pads or [p for p in self.nets[net] if p.net == net]
        if len(pads) < 2:
            return True, 'single'
        chain = self.chain_order(pads)
        before = (sum(len(self.segs[l]) for l in range(self.NL)), len(self.vias))
        for a, b in zip(chain, chain[1:]):
            pts, why = self.route_pair(net, a, b, layer_bias, max_states)
            if pts is None:
                self.remove_net(net)
                return False, why
            lines, vias = self.path_to_plan(pts)
            # commit immediately so later segments avoid this one
            self.add_net_route(net, lines, vias)
        self.stats['nets'] += 1
        return True, 'ok'

    # ---------- IO ----------
    def dump_plan(self, path):
        out = []
        for net, d in self.plan.items():
            out.append({'net': net, 'width': TRACK_W,
                        'lines': d['lines'], 'vias': d['vias'], 'failed': False})
        json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return len(out)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--board', required=True)
    ap.add_argument('--out', required=True)
    ap.add_argument('--nets', default='', help='comma list or group name for a test run')
    ap.add_argument('--max-states', type=int, default=1500000)
    ap.add_argument('--verbose', action='store_true')
    args = ap.parse_args()

    dump = json.load(open(args.board, encoding='utf-8'))
    r = Router(dump, verbose=args.verbose)
    r._seg_buckets_init()
    groups = r.net_order()
    print('grid', r.nx, 'x', r.ny, 'layers', r.NL)
    print('groups', {k: len(v) for k, v in groups.items()})
    print('pads', len(r.pads), 'signal nets', sum(len(v) for v in groups.values()))

    if args.nets:
        if args.nets in groups:
            nets = groups[args.nets]
        else:
            nets = [n for n in args.nets.split(',') if n]
    else:
        nets = groups['global'] + groups['bus5'] + groups['other_multi'] + groups['two_long'] + groups['local']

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
                print('[%d/%d] %s OK %.1fs tracks=%d vias=%d' % (i + 1, len(nets), net, dt, r.stats['tracks'], r.stats['vias']))
        else:
            failed.append((net, why))
            print('[%d/%d] %s FAIL (%s) %.1fs' % (i + 1, len(nets), net, why, dt))
    print('done %.1fs ok=%d fail=%d tracks=%d vias=%d length=%.0f mil' %
          (time.time() - t0, ok, len(failed), r.stats['tracks'], r.stats['vias'], r.stats['length']))
    for x in failed:
        print('  FAIL', x)
    n = r.dump_plan(args.out)
    print('plan nets', n, '->', args.out)
    return 0 if not failed else 1


if __name__ == '__main__':
    sys.exit(main())
