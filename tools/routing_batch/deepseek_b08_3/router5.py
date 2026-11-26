#!/usr/bin/env python3
"""Offline multi-source A* router for B08-3_FC1 residual nets (no EDA access).

Extends model5.Model with:
  * pad-hub start/goal sets (a THT/SMD pad is copper where the pad is; a route
    may terminate anywhere inside the pad, on any pad layer)
  * multi-source / multi-goal A* with a Euclidean distance-transform heuristic
  * incremental multi-pad attachment (each pad joins the nearest routed piece)
  * rip-up-and-retry rounds restricted to newly planned nets only (applied
    138 nets are permanent obstacles and are never removed)
"""
import heapq
import json
import math
import time

import numpy as np
from scipy import ndimage

from model5 import (Model, STEP, NL, NEW_W, NEW_VIA_R, CLR, EDGE_TRACK,
                    dist_pad, dist_pad_vec)

SQ2 = math.sqrt(2.0)
DIRS = [(1, 0, STEP), (-1, 0, STEP), (0, 1, STEP), (0, -1, STEP),
        (1, 1, STEP * SQ2), (1, -1, STEP * SQ2), (-1, 1, STEP * SQ2), (-1, -1, STEP * SQ2)]
LAYER_PREF = [0, 0, 1, 1, 2, 2]
DIR_PENALTY = 4.0


class Router(Model):
    def __init__(self, dump, verbose=True):
        super().__init__(dump, verbose)
        self.stats = {'nets': 0, 'pairs': 0, 'states': 0, 'astar_s': 0.0}

    # ---------------- pads ----------------
    def pad_hubs(self, net, pad, tol=4.0):
        """Free cells strictly inside the pad copper, on every layer of the pad."""
        out = []
        nx, ny = self.nx, self.ny
        R = max(pad.w, pad.h) / 2.0 + tol + 2 * STEP
        ix0 = max(0, int(math.floor((pad.x - R - self.xmin) / STEP)))
        ix1 = min(nx - 1, int(math.ceil((pad.x + R - self.xmin) / STEP)))
        iy0 = max(0, int(math.floor((pad.y - R - self.ymin) / STEP)))
        iy1 = min(ny - 1, int(math.ceil((pad.y + R - self.ymin) / STEP)))
        for l in pad.layers:
            b = self.blocked[l]
            for iy in range(iy0, iy1 + 1):
                y = self.ymin + iy * STEP
                base = iy * nx
                for ix in range(ix0, ix1 + 1):
                    if b[base + ix]:
                        continue
                    x = self.xmin + ix * STEP
                    if dist_pad(x, y, pad) <= tol:
                        out.append((l, ix, iy))
        return out

    # ---------------- A* ----------------
    def astar(self, starts, goal_mask, max_states=3000000, hw=1.2,
              via_cost=140.0, turn_cost=5.0, seed=None, verbose=False):
        nx, ny, N = self.nx, self.ny, self.N
        if goal_mask.sum() == 0:
            return None, 'no_goal', 0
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
            if states > max_states:
                return None, 'budget', states
            l = node // N
            rem = node - l * N
            iy = rem // nx
            ix = rem - iy * nx
            b = self.blocked[l]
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
                    push(heap, (ng + hw * float(edt[nyi, nxi]), ng, nid, di))
            idx0 = iy * nx + ix
            if self.via_ok(ix, iy):
                for l2 in range(NL):
                    if l2 == l:
                        continue
                    nid = l2 * N + idx0
                    if closed[nid]:
                        continue
                    ng = gc + via_cost
                    if ng < g[nid]:
                        g[nid] = ng
                        parent[nid] = node
                        push(heap, (ng + hw * float(edt[iy, ix]), ng, nid, -1))
        return None, 'unreachable', states

    # ---------------- path handling ----------------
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
                if run:
                    vias.append((run[-1][0], run[-1][1]))
                cur_l = l
                run = [(x, y)]
            else:
                run.append((x, y))
        for i in range(len(run) - 1):
            lines.append((cur_l, run[i][0], run[i][1], run[i + 1][0], run[i + 1][1]))
        # merge collinear consecutive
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
            self._stamp_line(tmp[ln['Layer']], ln['X1'], ln['Y1'], ln['X2'], ln['Y2'], 2.5)
        for (x, y) in p['vias']:
            for l in range(NL):
                self._stamp_disc(tmp[l], x, y, 2.5)
        goal |= (tmp.reshape(-1) != 0)
        return goal

    def add_pad_hubs(self, goal, hubs):
        for (l, ix, iy) in hubs:
            goal[l * self.N + iy * self.nx + ix] = True

    # ---------------- net ----------------
    def route_net(self, net, max_states=3000000, hw=1.2, via_cost=140.0,
                  verbose=False, root_tries=6):
        self.select_net(net)
        pads = list(self.nets.get(net, []))
        if len(pads) < 2:
            return True, 'single', 0
        hubs = []
        for p in pads:
            h = self.pad_hubs(net, p)
            if not h:
                return False, 'no_hub:%s.%s' % (p.des, p.pin), 0
            hubs.append(h)
        # order pads: fewest hub cells first, then nearest-neighbour chain
        idx = list(range(len(pads)))
        idx.sort(key=lambda i: len(hubs[i]))
        best_why = 'unreachable'
        total = 0
        for attempt in range(min(root_tries, len(idx))):
            root = idx[attempt]
            self.drop_net(net)
            self.select_net(net)
            goal = self.goal_from_plan(net)
            self.add_pad_hubs(goal, hubs[root])
            connected = [root]
            todo = [i for i in idx if i != root]
            ok = True
            st_total = 0
            while todo:
                def d2(i):
                    p = pads[i]
                    return min((p.x - pads[j].x) ** 2 + (p.y - pads[j].y) ** 2
                               for j in connected)
                todo.sort(key=d2)
                i = todo[0]
                t0 = time.time()
                pts, why, st = self.astar(hubs[i], goal, max_states, hw, via_cost)
                st_total += st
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
                self.stats['pairs'] += 1
                goal = self.goal_from_plan(net)
                self.add_pad_hubs(goal, hubs[i])
                connected.append(i)
                todo.pop(0)
                if verbose:
                    print('    %s.%s <- %s (%d states)' %
                          (pads[i].des, pads[i].pin, why, st), flush=True)
            total += st_total
            if ok:
                self.stats['nets'] += 1
                return True, 'ok', total
            self.drop_net(net)
            self.select_net(net)
        return False, best_why, total

    # ---------------- plan output ----------------
    def dump_plan(self, path, only=None):
        out = []
        for net, p in self.plan.items():
            if not p['lines'] and not p['vias']:
                continue
            out.append({'net': net, 'width': NEW_W,
                        'lines': [{'Layer': int(l), 'X1': float(x1), 'Y1': float(y1),
                                   'X2': float(x2), 'Y2': float(y2)}
                                  for (l, x1, y1, x2, y2) in
                                  [tuple([ln['Layer'], ln['X1'], ln['Y1'], ln['X2'], ln['Y2']])
                                   for ln in p['lines']]],
                        'vias': [[float(x), float(y)] for (x, y) in p['vias']],
                        'failed': False})
        json.dump(out, open(path, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return len(out)
