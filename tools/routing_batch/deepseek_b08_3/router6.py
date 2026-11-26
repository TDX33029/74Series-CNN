#!/usr/bin/env python3
"""Offline A* router for B08-3_FC1 residual nets on top of model6.

Key properties
  * 5 mil grid, 6 layers, H/V/45 + vias (no other angles)
  * pad-hub terminals: a route may start/stop anywhere its 5 mil track still
    overlaps the pad copper, on any layer the pad exists on
  * multi-source / multi-goal A*, Euclidean distance-transform heuristic
  * incremental multi-pad attachment
  * difficulty ordering by seeded-only reachable-corridor size (most
    constrained first), plus rip-up/retry for the rest
Pure geometry, no EDA.
"""
import collections
import heapq
import json
import math
import time

import numpy as np
from scipy import ndimage

from model6 import (Model, STEP, NL, NEW_W, NEW_VIA_R, CLR, EDGE_TRACK,
                    dist_pad)

SQ2 = math.sqrt(2.0)
DIRS = [(1, 0, STEP), (-1, 0, STEP), (0, 1, STEP), (0, -1, STEP),
        (1, 1, STEP * SQ2), (1, -1, STEP * SQ2), (-1, 1, STEP * SQ2), (-1, -1, STEP * SQ2)]
LAYER_PREF = [0, 0, 1, 1, 2, 2]
DIR_PENALTY = 4.0


class Router6(Model):
    def __init__(self, dump, verbose=True):
        super().__init__(dump, verbose)
        self.stats = {'nets': 0, 'pairs': 0, 'states': 0, 'astar_s': 0.0}
        self._blk_cache = {}
        self._via_cache = None
        self._via_epoch = None

    # ---------------- masks ----------------
    def masks(self, net, soft_mode=False):
        key = (net, soft_mode)
        c = self._blk_cache.get(key)
        if c is not None:
            return c
        # bounded cache: a full 78-net cache is ~1 GB, so keep only the last 3
        if len(self._blk_cache) > 3:
            self._blk_cache.clear()
        self.prepare_own(net)
        oid = self.net_id.get(net, 0)
        blk = np.zeros((NL, self.ny, self.nx), bool)
        for l in range(NL):
            foreign = (self.pad_count[l] - self.own_cnt_t[l]) > 0
            f = foreign | (self.seed_track[l] > 0) | self.edge
            ot = self.new_owner_track[l]
            if not soft_mode:
                f |= (ot != 0) & (ot != oid)   # -1 = conflict cell, blocks everyone
            vb = self.via_block[l]
            f |= (vb != 0) & (vb != oid) & (vb > 0)
            blk[l] = f
        fv = np.zeros((self.ny, self.nx), bool)
        self.prepare_own(net)
        for l in range(NL):
            fv |= (self.pad_count_via[l] - self.own_cnt_v[l]) > 0
            fv |= (self.seed_via[l] > 0)
            ov = self.new_owner_via[l]
            if not soft_mode:
                fv |= (ov != 0) & (ov != oid)   # -1 blocks everyone
        fv |= self.edge
        c = (blk, fv)
        self._blk_cache[key] = c
        return c

    def invalidate(self, net=None):
        if net is None:
            self._blk_cache.clear()
        else:
            self._blk_cache.pop(net, None)

    def hard_masks(self, net):
        """Seeded copper + pads only (ignores all newly planned nets)."""
        self.prepare_own(net)
        blk = np.zeros((NL, self.ny, self.nx), bool)
        for l in range(NL):
            blk[l] = ((self.pad_count[l] - self.own_cnt_t[l]) > 0) | (self.seed_track[l] > 0) | self.edge
        fv = np.zeros((self.ny, self.nx), bool)
        for l in range(NL):
            fv |= (self.pad_count_via[l] > 0) | (self.seed_via[l] > 0)
        fv |= self.edge
        return blk, fv

    # ---------------- pad hubs ----------------
    def pad_hub(self, net, pad, tol=2.0, soft_mode=None):
        out = []
        nx, ny = self.nx, self.ny
        R = max(pad.w, pad.h) / 2.0 + tol + 1.0
        ix0 = max(0, int(math.floor((pad.x - R - self.xmin) / STEP)))
        ix1 = min(nx - 1, int(math.ceil((pad.x + R - self.xmin) / STEP)))
        iy0 = max(0, int(math.floor((pad.y - R - self.ymin) / STEP)))
        iy1 = min(ny - 1, int(math.ceil((pad.y + R - self.ymin) / STEP)))
        blk, fv = self.masks(net, bool(getattr(self, '_soft_mode', False))
                             if soft_mode is None else soft_mode)
        for l in pad.layers:
            b = blk[l]
            for iy in range(iy0, iy1 + 1):
                y = self.ymin + iy * STEP
                for ix in range(ix0, ix1 + 1):
                    if b[iy, ix]:
                        continue
                    if dist_pad(self.gx(ix), y, pad) <= tol:
                        out.append((l, ix, iy))
        return out

    # ---------------- connectivity probe ----------------
    def pocket(self, net, pad, blk, fv, tol=-1.0):
        """Reachable cells (6-layer, via-linked) from this pad hub."""
        nx, ny = self.nx, self.ny
        R = max(pad.w, pad.h) / 2.0 + tol + 1.0
        ix0 = max(0, int(math.floor((pad.x - R - self.xmin) / STEP)))
        ix1 = min(nx - 1, int(math.ceil((pad.x + R - self.xmin) / STEP)))
        iy0 = max(0, int(math.floor((pad.y - R - self.ymin) / STEP)))
        iy1 = min(ny - 1, int(math.ceil((pad.y + R - self.ymin) / STEP)))
        seeds = []
        for l in pad.layers:
            b = blk[l]
            for iy in range(iy0, iy1 + 1):
                y = self.ymin + iy * STEP
                for ix in range(ix0, ix1 + 1):
                    if b[iy, ix]:
                        continue
                    if dist_pad(self.gx(ix), y, pad) <= tol:
                        seeds.append((l, ix, iy))
        seen = np.zeros((NL, ny, nx), bool)
        q = collections.deque()
        for (l, ix, iy) in seeds:
            seen[l, iy, ix] = True
            q.append((l, ix, iy))
        pref = None
        while q:
            l, x, y = q.popleft()
            b = blk[l]
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
                X, Y = x + dx, y + dy
                if 0 <= X < nx and 0 <= Y < ny and not seen[l, Y, X] and not b[Y, X]:
                    seen[l, Y, X] = True
                    q.append((l, X, Y))
            if not fv[y, x]:
                for l2 in range(NL):
                    if not seen[l2, y, x] and not blk[l2][y, x]:
                        seen[l2, y, x] = True
                        q.append((l2, x, y))
        return seen, seeds

    # ---------------- A* ----------------
    def astar(self, net, starts, goal_mask, max_states=4000000, hw=1.2,
              via_cost=140.0, turn_cost=5.0, verbose=False, soft=None,
              soft_mode=False, max_cost=None):
        """soft: optional (NL,ny,nx) float32 add-on cost per track cell."""
        nx, ny, N = self.nx, self.ny, self.N
        if goal_mask.sum() == 0:
            return None, 'no_goal', 0
        blk, fv = self.masks(net, soft_mode)
        g2 = goal_mask.reshape(NL, ny, nx).any(axis=0)
        edt = (ndimage.distance_transform_edt(~g2) * STEP).astype(np.float32)
        INF = np.float32(1e30)
        g = np.full(NL * N, INF, np.float32)
        parent = np.full(NL * N, -1, np.int32)
        closed = np.zeros(NL * N, bool)
        heap = []
        for (l, ix, iy) in starts:
            s = l * N + iy * nx + ix
            if g[s] == 0.0:
                continue
            g[s] = 0.0
            heapq.heappush(heap, (float(edt[iy, ix]) * hw, 0.0, s, -1))
        states = 0
        xminb = self.xmin + EDGE_TRACK
        xmaxb = self.xmax - EDGE_TRACK
        yminb = self.ymin + EDGE_TRACK
        ymaxb = self.ymax - EDGE_TRACK
        pop = heapq.heappop
        push = heapq.heappush
        while heap:
            f, gc, node, d = pop(heap)
            if closed[node]:
                continue
            closed[node] = True
            states += 1
            if goal_mask[node]:
                pts = [node]
                cur = node
                while parent[cur] >= 0:
                    cur = int(parent[cur])
                    pts.append(cur)
                pts.reverse()
                dec = []
                for nd in pts:
                    l = nd // N
                    rem = nd - l * N
                    dec.append((l, rem % nx, rem // nx))
                return dec, 'ok', states
            if max_cost is not None and gc > max_cost:
                closed[node] = True
                continue
            if states > max_states:
                return None, 'budget', states
            l = node // N
            rem = node - l * N
            iy = rem // nx
            ix = rem - iy * nx
            b = blk[l]
            x = self.xmin + ix * STEP
            y = self.ymin + iy * STEP
            if x < xminb or x > xmaxb or y < yminb or y > ymaxb:
                continue
            pref = LAYER_PREF[l]
            for di, (dx, dy, step) in enumerate(DIRS):
                nxi = ix + dx
                nyi = iy + dy
                if nxi < 0 or nyi < 0 or nxi >= nx or nyi >= ny:
                    continue
                if b[nyi, nxi]:
                    continue
                nid = l * N + nyi * nx + nxi
                if closed[nid]:
                    continue
                add = step + (turn_cost if d >= 0 and d != di else 0.0)
                if pref == 1 and dy != 0:
                    add += DIR_PENALTY
                elif pref == 2 and dx != 0:
                    add += DIR_PENALTY
                if soft is not None:
                    add += float(soft[l, nyi, nxi])
                ng = gc + add
                if ng < g[nid]:
                    g[nid] = ng
                    parent[nid] = node
                    push(heap, (ng + hw * float(edt[nyi, nxi]), ng, nid, di))
            if not fv[iy, ix]:
                base = iy * nx + ix
                for l2 in range(NL):
                    if l2 == l:
                        continue
                    nid = l2 * N + base
                    if closed[nid]:
                        continue
                    ng = gc + via_cost
                    if ng < g[nid]:
                        g[nid] = ng
                        parent[nid] = node
                        push(heap, (ng + hw * float(edt[iy, ix]), ng, nid, -1))
        return None, 'unreachable', states

    # ---------------- path ---------------
    def path_to_copper(self, pts):
        lines = []
        vias = []
        cur_l = pts[0][0]
        run = [(self.gx(pts[0][1]), self.gy(pts[0][2]))]
        for (l, ix, iy) in pts[1:]:
            x, y = self.gx(ix), self.gy(iy)
            if l != cur_l:
                for i in range(len(run) - 1):
                    lines.append((cur_l, run[i][0], run[i][1], run[i + 1][0], run[i + 1][1]))
                vias.append((run[-1][0], run[-1][1]))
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

    def goal_from_plan(self, net):
        goal = np.zeros(NL * self.N, bool)
        p = self.plan.get(net)
        if not p:
            return goal
        tmp = np.zeros((NL, self.ny, self.nx), np.uint8)
        for ln in p['lines']:
            self.stamp_line(tmp[ln['Layer']], ln['X1'], ln['Y1'], ln['X2'], ln['Y2'], 2.5)
        for (x, y) in p['vias']:
            for l in range(NL):
                self.stamp_disc(tmp[l], x, y, 2.5)
        goal |= (tmp.reshape(-1) != 0)
        return goal

    @staticmethod
    def add_hubs(goal, hubs, N, nx):
        for (l, ix, iy) in hubs:
            goal[l * N + iy * nx + ix] = True

    # ---------------- net ----------------
    def route_net_soft(self, net, soft=None, max_states=4000000, hw=1.2,
                       via_cost=140.0, root_tries=4, soft_mode=False, detour=2.2):
        return self.route_net(net, max_states, hw, via_cost, root_tries,
                              soft=soft, soft_mode=soft_mode, detour=detour)

    def route_net(self, net, max_states=4000000, hw=1.2, via_cost=140.0,
                  root_tries=6, verbose=False, soft=None, soft_mode=False,
                  detour=2.2):
        """Route one net.  Default is HARD mode: every other planned net's
        copper is an obstacle.  soft_mode=True lets A* cross other planned
        copper at the extra `soft` cost (used by the congestion loop)."""
        self._soft = soft
        self._soft_mode = soft_mode
        pads = self.net_pads(net)
        if len(pads) < 2:
            return True, 'single', 0
        hubs = []
        for p in pads:
            h = self.pad_hub(net, p)
            if not h:
                return False, 'no_hub:%s.%s' % (p.des, p.pin), 0
            hubs.append(h)
        order = sorted(range(len(pads)), key=lambda i: len(hubs[i]))
        best_why, total = 'unreachable', 0
        for attempt in range(min(root_tries, len(order))):
            root = order[attempt]
            self.drop_net(net)
            self.invalidate()
            goal = np.zeros(NL * self.N, bool)
            self.add_hubs(goal, hubs[root], self.N, self.nx)
            connected = [root]
            todo = [i for i in order if i != root]
            ok = True
            while todo:
                def d2(i):
                    p = pads[i]
                    return min((p.x - pads[j].x) ** 2 + (p.y - pads[j].y) ** 2
                               for j in connected)
                todo.sort(key=d2)
                i = todo[0]
                t0 = time.time()
                # cap the detour so a net cannot lay a long wall across the
                # board: legal routing stays within a few times the direct run
                p_goal = pads[i]
                # approximate the direct distance to the nearest connected pad
                dmin = min(((p_goal.x - pads[j].x) ** 2 +
                            (p_goal.y - pads[j].y) ** 2) ** 0.5
                           for j in connected)
                cap = max(1500.0, detour * dmin)
                pts, why, st = self.astar(net, hubs[i], goal, max_states, hw, via_cost,
                                          soft=getattr(self, '_soft', None),
                                          soft_mode=getattr(self, '_soft_mode', False),
                                          max_cost=cap)
                total += st
                self.stats['states'] += st
                self.stats['astar_s'] += time.time() - t0
                if pts is None:
                    ok = False
                    best_why = why
                    break
                lines, vias = self.path_to_copper(pts)
                if not lines:
                    ok = False
                    best_why = 'degenerate'
                    break
                for (l, x1, y1, x2, y2) in lines:
                    self.commit_segment(net, l, x1, y1, x2, y2)
                for (x, y) in vias:
                    self.commit_via(net, x, y)
                self.invalidate(net)
                self.stats['pairs'] += 1
                goal = self.goal_from_plan(net)
                self.add_hubs(goal, hubs[i], self.N, self.nx)
                connected.append(i)
                todo.pop(0)
            if ok:
                self.stats['nets'] += 1
                return True, 'ok', total
            self.drop_net(net)
            self.invalidate()
        return False, best_why, total

    # ---------------- output ----------------
    def dump_plan(self, path):
        out = []
        for net, p in self.plan.items():
            if not p['lines'] and not p['vias']:
                continue
            out.append({'net': net, 'width': NEW_W,
                        'lines': [{'Layer': int(ln['Layer']), 'X1': float(ln['X1']),
                                   'Y1': float(ln['Y1']), 'X2': float(ln['X2']),
                                   'Y2': float(ln['Y2'])} for ln in p['lines']],
                        'vias': [[float(x), float(y)] for (x, y) in p['vias']],
                        'failed': False})
        out.sort(key=lambda e: e['net'])
        json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return len(out)
