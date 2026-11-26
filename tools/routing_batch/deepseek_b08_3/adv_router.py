#!/usr/bin/env python3
"""Advanced OFFLINE router for B08-3_FC1 residual signal nets (no EDA access).

Built on manual_router2's validated 5mil/6-layer mask model, with these
improvements over route_targeted.py:

  1. Pad-hub multi-layer starts/goals: a plated through-hole pad is copper on
     every copper layer, so a route may leave/enter it on any layer. The old
     router forced the first common layer only, which made every LED net
     "unreachable".
  2. Multi-source A* (all hub cells of the pad) and multi-goal A* (any cell of
     the net's already-connected copper).  Heuristic is a Euclidean distance
     transform of the goal set -> admissible.
  3. Incremental multi-pad routing: each remaining pad is attached to the
     nearest existing piece of the net instead of a fixed chain.
  4. Wider board-edge keepout (30 mil) because the real outline sits ~5 mil
     inside the AABB bbox at the top (proved by the 8 Board-Outline violations
     in _final_chunks_drc.json).

Everything here is pure geometry on the JSON dump.
"""
import heapq
import json
import math
import sys
import time

import numpy as np
from scipy import ndimage

sys.path.insert(0, 'tools/B06_batch/route_b062')
import manual_router2 as m  # noqa: E402

STEP = m.STEP
SQ2 = math.sqrt(2.0)

# Board-edge keepout, mil.  Real outline top edge is at bbox maxY-5.
EDGE_TRACK = 30.0
EDGE_VIA = 36.0
m.EDGE_TRACK = EDGE_TRACK
m.EDGE_VIA = EDGE_VIA

DIRS = m.DIRS


class AdvRouter(m.Router):
    def __init__(self, dump, verbose=False):
        super().__init__(dump, verbose)
        m.EDGE_TRACK = EDGE_TRACK
        m.EDGE_VIA = EDGE_VIA
        self.ny_, self.nx_ = self.ny, self.nx
        self.padT2 = [a.reshape(self.ny, self.nx) for a in self.pad_count_track]
        self.padV2 = [a.reshape(self.ny, self.nx) for a in self.pad_count_via]
        self.occT2 = [a.reshape(self.ny, self.nx) for a in self.occ_track]
        self.occV2 = [a.reshape(self.ny, self.nx) for a in self.occ_via]
        xs = self.xmin + np.arange(self.nx) * STEP
        ys = self.ymin + np.arange(self.ny) * STEP
        self.band = (((ys < self.ymin + EDGE_TRACK) | (ys > self.ymax - EDGE_TRACK))[:, None]
                     | ((xs < self.xmin + EDGE_TRACK) | (xs > self.xmax - EDGE_TRACK))[None, :])
        self._own_cache = {}
        self.stats2 = {'nets': 0, 'pairs': 0, 'astar_states': 0, 'astar_time': 0.0}

    # ---------------- masks ----------------
    def invalidate(self):
        self._own_cache.clear()

    def net_arrays(self, net):
        """(own_mask, blocked_bytearrays, own_v) for this net at current copper."""
        c = self._own_cache.get(net)
        if c is not None:
            return c
        own_t, own_v = self.own_sets(net)
        NL, ny, nx = self.NL, self.ny, self.nx
        own = np.zeros((NL, ny, nx), bool)
        for l in range(NL):
            s = own_t[l]
            if s:
                a = np.fromiter(s, np.int64, len(s))
                own[l].reshape(-1)[a] = True
        val = self.net_val[net]
        blocked = np.zeros((NL, ny, nx), bool)
        for l in range(NL):
            cnt = self.padT2[l]
            occ = self.occT2[l]
            blocked[l] = self.band | (((cnt > 0) & ~(own[l] & (cnt == 1)))
                                      | ((occ != 0) & (occ != val)))
        bl = [blocked[l].tobytes() for l in range(NL)]
        c = (own, bl, own_v)
        self._own_cache[net] = c
        return c

    # ---------------- pad hubs ----------------
    def pad_hub(self, net, pad, tol=4.0):
        """Cells inside the pad copper (dist<=tol) on every layer the pad has."""
        own, bl, own_v = self.net_arrays(net)
        nx, ny = self.nx, self.ny
        R = max(pad.w, pad.h) / 2.0 + tol + 2 * STEP
        ix0 = max(0, int(math.floor((pad.x - R - self.xmin) / STEP)))
        ix1 = min(nx - 1, int(math.ceil((pad.x + R - self.xmin) / STEP)))
        iy0 = max(0, int(math.floor((pad.y - R - self.ymin) / STEP)))
        iy1 = min(ny - 1, int(math.ceil((pad.y + R - self.ymin) / STEP)))
        res = []
        for l in pad.layers:
            b = bl[l]
            for iy in range(iy0, iy1 + 1):
                y = self.ymin + iy * STEP
                base = iy * nx
                for ix in range(ix0, ix1 + 1):
                    if b[base + ix]:
                        continue
                    x = self.xmin + ix * STEP
                    if m.dist_pad(x, y, pad) <= tol:
                        res.append((ix, iy, l))
        # fallback: nearest legal cell inside the pad margin
        if not res:
            for p in [pad]:
                c = self._pad_cells(p, m.PAD_MARGIN)
                if c:
                    ix0b, ix1b, iy0b, iy1b, D = c
                    ys, xs = np.nonzero(D < m.PAD_MARGIN + 2.0)
                    for yy, xx in zip(ys, xs):
                        for l in p.layers:
                            iy = iy0b + int(yy)
                            ix = ix0b + int(xx)
                            if not bl[l][iy * nx + ix]:
                                res.append((ix, iy, l))
                                break
                        if res:
                            break
        return res

    # ---------------- A* ----------------
    def astar(self, net, starts, goal_flat, max_states=2000000, hw=1.25,
              via_cost=110.0, turn_cost=6.0):
        nx, ny, NL, N = self.nx, self.ny, self.NL, self.N
        val = self.net_val[net]
        own, bl, own_v = self.net_arrays(net)
        goal2 = goal_flat.reshape(NL, N).any(axis=0).reshape(ny, nx)
        if not goal2.any():
            return None, 'no_goal', 0
        edt = (ndimage.distance_transform_edt(~goal2) * STEP).astype(np.float32)
        INF = float('inf')
        g = np.full(NL * N, INF, np.float32)
        parent = np.full(NL * N, -1, np.int32)
        closed = np.zeros(NL * N, bool)
        heap = []
        push = heapq.heappush
        pop = heapq.heappop
        for (ix, iy, l) in starts:
            s = l * N + iy * nx + ix
            if g[s] == 0.0:
                continue
            g[s] = 0.0
            push(heap, (float(edt[iy, ix]) * hw, 0.0, s, -1))
        LAYER_PREF = [0, 0, 1, 1, 2, 2]
        DIR_PENALTY = 4.0
        ops = []
        gx0 = self.xmin
        gy0 = self.ymin
        xmax = self.xmax - EDGE_TRACK
        ymax = self.ymax - EDGE_TRACK
        xminb = self.xmin + EDGE_TRACK
        yminb = self.ymin + EDGE_TRACK
        states = 0
        while heap:
            f, gc, node, d = pop(heap)
            if closed[node]:
                continue
            closed[node] = True
            states += 1
            if goal_flat[node]:
                pts = [node]
                cur = node
                while parent[cur] >= 0:
                    cur = int(parent[cur])
                    pts.append(cur)
                pts.reverse()
                return pts, 'ok', states
            if states > max_states:
                return None, 'budget', states
            l = node // N
            rem = node - l * N
            iy = rem // nx
            ix = rem - iy * nx
            b = bl[l]
            x = gx0 + ix * STEP
            y = gy0 + iy * STEP
            pref = LAYER_PREF[l]
            for di, (dx, dy, step) in enumerate(DIRS):
                nxi = ix + dx
                nyi = iy + dy
                if nxi < 0 or nyi < 0 or nxi >= nx or nyi >= ny:
                    continue
                if x < xminb or x > xmax or y < yminb or y > ymax:
                    continue
                idx = nyi * nx + nxi
                if b[idx]:
                    continue
                nid = l * N + idx
                if closed[nid]:
                    continue
                add = step + (turn_cost if d >= 0 and d != di else 0.0)
                if pref == 1 and dy != 0:
                    add += DIR_PENALTY
                elif pref == 2 and dx != 0:
                    add += DIR_PENALTY
                ng = gc + add
                if ng < g[nid]:
                    g[nid] = ng
                    parent[nid] = node
                    x2 = gx0 + nxi * STEP
                    y2 = gy0 + nyi * STEP
                    hh = math.hypot(x2 - gx0 - (x - gx0), 0.0)  # placeholder
                    push(heap, (ng + hw * float(edt[nyi, nxi]), ng, nid, di))
            # via
            if self._via_ok(net, ix, iy, own_v, val):
                for l2 in range(NL):
                    if l2 == l:
                        continue
                    nid = l2 * N + iy * nx + ix
                    if closed[nid]:
                        continue
                    ng = gc + via_cost
                    if ng < g[nid]:
                        g[nid] = ng
                        parent[nid] = node
                        push(heap, (ng + hw * float(edt[iy, ix]), ng, nid, -1))
        return None, 'unreachable', states

    def _via_ok(self, net, ix, iy, own_v, val):
        key = iy * self.nx + ix
        for l in range(self.NL):
            if self.padV2[l][iy, ix]:
                return False
            v = int(self.occV2[l][iy, ix])
            if v != 0 and v != val:
                return False
        return True

    # ---------------- path -> plan ----------------
    def path_lines(self, pts):
        vias = []
        lines = []
        arc = [pts[0]]
        def flush(l, run):
            for i in range(len(run) - 1):
                a, b = run[i], run[i + 1]
                x1, y1 = self.gx(a[0]), self.gy(a[1])
                x2, y2 = self.gx(b[0]), self.gy(b[1])
                lines.append((l, x1, y1, x2, y2))
        for p in pts[1:]:
            if p[2] != arc[-1][2]:
                flush(arc[-1][2], arc)
                x, y = self.gx(p[0]), self.gy(p[1])
                vias.append((x, y))
                arc = [p]
            else:
                arc.append(p)
        flush(arc[-1][2], arc)
        return lines, vias

    # ---------------- net routing ----------------
    def route_net_adv(self, net, max_states=2000000, hw=1.25, via_cost=110.0,
                      roots=3, verbose=False):
        pads = [p for p in self.nets[net] if p.net == net]
        if len(pads) < 2:
            return True, 'single', 0
        hubs = {}
        for p in pads:
            h = self.pad_hub(net, p)
            if not h:
                return False, 'no_hub', 0
            hubs[id(p)] = h
        total_states = 0
        order = sorted(pads, key=lambda p: len(hubs[id(p)]))
        if len(order) > 2:
            # root preference: most constrained pad, but try a couple of options
            order = order[:roots] + [p for p in pads if p not in order[:roots]]
        for root in order[:roots]:
            self.remove_net(net)
            self.invalidate()
            ok, why, st = self._try_from(net, root, pads, hubs, max_states, hw, via_cost, verbose)
            total_states += st
            if ok:
                self.stats2['nets'] += 1
                return True, 'ok', total_states
        return False, why, total_states

    def _try_from(self, net, root, pads, hubs, max_states, hw, via_cost, verbose):
        NL, N = self.NL, self.N
        goal = np.zeros(NL * N, bool)
        for (ix, iy, l) in hubs[id(root)]:
            goal[l * N + iy * self.nx + ix] = True
        connected = [root]
        remaining = [p for p in pads if p is not root]
        states = 0
        while remaining:
            # nearest remaining pad to connected set (pad centres)
            def d2(p):
                return min((p.x - q.x) ** 2 + (p.y - q.y) ** 2 for q in connected)
            remaining.sort(key=d2)
            pad = remaining[0]
            t0 = time.time()
            pts, why, st = self.astar(net, hubs[id(pad)], goal, max_states, hw, via_cost)
            states += st
            self.stats2['astar_states'] += st
            self.stats2['astar_time'] += time.time() - t0
            if pts is None:
                self.remove_net(net)
                self.invalidate()
                return False, why, states
            lines, vias = self.path_lines(pts)
            if not lines:
                self.remove_net(net)
                self.invalidate()
                return False, 'zero_length', states
            self.add_net_route(net, lines, vias)
            self.stats2['pairs'] += 1
            # extend goal with narrow stamp of the new copper
            self._stamp_narrow(goal, lines, vias)
            for (ix, iy, l) in hubs[id(pad)]:
                goal[l * N + iy * self.nx + ix] = True
            connected.append(pad)
            remaining.pop(0)
            self.invalidate()
            if verbose:
                print('    pad %s.%s connected (%d states, %.1fs)' %
                      (pad.des, pad.pin, st, time.time() - t0), flush=True)
        return True, 'ok', states

    def _stamp_narrow(self, goal, lines, vias):
        N = self.N
        tmp = np.zeros((self.NL, N), np.int16)
        for (l, x1, y1, x2, y2) in lines:
            m.stamp_seg([tmp[l]], x1, y1, x2, y2, 6.0, 1)
        for (x, y) in vias:
            for l in range(self.NL):
                m.stamp_disc([tmp[l]], x, y, 6.0, 1)
        goal |= (tmp.reshape(-1) != 0)


def load(board, targets, needs_path):
    dump = json.load(open(board, encoding='utf-8'))
    needs = json.load(open(needs_path, encoding='utf-8')) if needs_path else targets
    return dump, needs


if __name__ == '__main__':
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument('--board', required=True)
    ap.add_argument('--nets', required=True, help='json list of net names')
    ap.add_argument('--out', required=True)
    ap.add_argument('--max-states', type=int, default=2000000)
    ap.add_argument('--hw', type=float, default=1.25)
    ap.add_argument('--via-cost', type=float, default=110.0)
    args = ap.parse_args()
    dump = json.load(open(args.board, encoding='utf-8'))
    targets = json.load(open(args.nets, encoding='utf-8'))
    r = AdvRouter(dump)
    for net in targets:
        t0 = time.time()
        ok, why, st = r.route_net_adv(net, args.max_states, args.hw, args.via_cost, verbose=True)
        print('%-38s %-6s %-12s states=%d %.1fs' % (net, 'OK' if ok else 'FAIL', why,
                                                     st, time.time() - t0), flush=True)
    r.dump_plan(args.out)
