#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""6-layer grid A* router for failed nets (offline). Exact clearance model of check21.
Grid 12.5 mil; moves H/V/45 only; direction state forbids 90-degree joints (dot==0).
Vias are through; via placement honours via-pad 47.5/49.31, via-via 26, via-track 19.
All obstacle radii are inflated by sqrt(R^2 + (L/2)^2) so that a rasterised point test
guarantees the whole (<=17.68 mil) segment respects the true radius R.
"""
import json, math, heapq, time, sys
import numpy as np

G = 12.5
KI0, KI1 = 2, 1006
KJ0, KJ1 = -313, -2
NX = KI1 - KI0 + 1
NY = KJ1 - KJ0 + 1
NL = 6
L2 = G * G / 2.0          # (17.6777/2)^2 = 78.125
PADH = 31.5
DIA = G * math.sqrt(2.0)  # 17.6777

def infl(R):
    return math.sqrt(R * R + L2)

ROOT = '.'

def load_pads(path=None):
    P = json.load(open(path or (ROOT + '/.work_conn_20261213/plan/pads_new_layout.json'), encoding='utf-8'))
    pads = []
    for ds, info in P.items():
        for q in info['pads']:
            w = q.get('width') or 63
            h = q.get('height') or 63
            if min(w, h) < 5:
                w = h = max(w, h)
            r = max(w, h) / 2.0
            pads.append(dict(ds=ds, pin=q.get('padNumber'), x=float(q['x']), y=float(q['y']),
                             r=r, net=q.get('net') or ''))
    return pads

def _cellbox(px, py, R):
    i0 = max(KI0, int(math.floor((px - R) / G)))
    i1 = min(KI1, int(math.ceil((px + R) / G)))
    j0 = max(KJ0, int(math.floor((py - R) / G)))
    j1 = min(KJ1, int(math.ceil((py + R) / G)))
    return i0, i1, j0, j1

def mark_circle(mask, px, py, R):
    i0, i1, j0, j1 = _cellbox(px, py, R)
    if i1 < i0 or j1 < j0:
        return
    xs = (np.arange(i0, i1 + 1) * G - px)[None, :]
    ys = (np.arange(j0, j1 + 1) * G - py)[:, None]
    d2 = xs * xs + ys * ys
    sub = mask[j0 - KJ0:j1 - KJ0 + 1, i0 - KI0:i1 - KI0 + 1]
    np.logical_or(sub, d2 < R * R, out=sub)

def mark_seg(mask, x1, y1, x2, y2, R):
    i0, i1, j0, j1 = _cellbox(min(x1, x2), min(y1, y2), R)
    a0, a1, b0, b1 = _cellbox(max(x1, x2), max(y1, y2), R)
    i0, i1 = min(i0, a0), max(i1, a1)
    j0, j1 = min(j0, b0), max(j1, b1)
    if i1 < i0 or j1 < j0:
        return
    xs = (np.arange(i0, i1 + 1) * G)[None, :]
    ys = (np.arange(j0, j1 + 1) * G)[:, None]
    dx = x2 - x1
    dy = y2 - y1
    l2 = dx * dx + dy * dy
    if l2 == 0:
        d2 = (xs - x1) ** 2 + (ys - y1) ** 2
    else:
        t = ((xs - x1) * dx + (ys - y1) * dy) / l2
        t = np.clip(t, 0.0, 1.0)
        d2 = (xs - (x1 + t * dx)) ** 2 + (ys - (y1 + t * dy)) ** 2
    sub = mask[j0 - KJ0:j1 - KJ0 + 1, i0 - KI0:i1 - KI0 + 1]
    np.logical_or(sub, d2 < R * R, out=sub)

def load_v28():
    V = json.load(open(ROOT + '/.work_conn_20261213/plan/plan_final_v28.json', encoding='utf-8'))
    segs, vias, ok, failed = [], [], [], []
    for e in V:
        if e['failed']:
            failed.append(e['net'])
            continue
        ok.append(e['net'])
        for ln in e['lines']:
            segs.append((float(ln['X1']), float(ln['Y1']), float(ln['X2']), float(ln['Y2']), int(ln['Layer'])))
        for v in e['vias']:
            vias.append((float(v[0]), float(v[1])))
    return V, segs, vias, ok, failed

class Maps:
    def __init__(self, pads, segs=None, vias=None):
        self.pads = pads
        pad_track = np.zeros((NY, NX), bool)
        pad_via = np.zeros((NY, NX), bool)
        for p in pads:
            mark_circle(pad_track, p['x'], p['y'], infl(p['r'] + 9.0))
            mark_circle(pad_via, p['x'], p['y'], infl(49.31))
        self.pad_track = pad_track
        self.pad_via = pad_via
        if segs is None:
            _, segs, vias, _, _ = load_v28()
        self.segs0 = segs
        self.vias0 = vias
        self.track = [np.zeros((NY, NX), bool) for _ in range(NL)]
        for (x1, y1, x2, y2, l) in segs:
            mark_seg(self.track[l], x1, y1, x2, y2, infl(12.0))
        for (x, y) in vias:
            for l in range(NL):
                mark_circle(self.track[l], x, y, infl(19.0))
        self.via = np.zeros((NY, NX), bool)
        for (x1, y1, x2, y2, l) in segs:
            mark_seg(self.via, x1, y1, x2, y2, infl(19.0))
        for (x, y) in vias:
            mark_circle(self.via, x, y, infl(26.0))
        self.via |= pad_via
        self.dirty = False

    def snapshot(self):
        """per-layer blocked track maps + via map as bytes"""
        self.tb = [t.tobytes() for t in self.track]
        self.vb = self.via.tobytes()

    def for_net(self, own_pads):
        """return (tb_bytes list, vb bytes) with own pads unblocked for tracks"""
        own = np.zeros((NY, NX), bool)
        for p in own_pads:
            mark_circle(own, p['x'], p['y'], infl(p['r'] + 9.0))
        mask = self.pad_track & ~own
        tb = [(self.track[l] | mask).tobytes() for l in range(NL)]
        return tb, self.via.tobytes()

    def commit(self, lines, vias):
        for ln in lines:
            l = ln['Layer']
            mark_seg(self.track[l], ln['X1'], ln['Y1'], ln['X2'], ln['Y2'], infl(12.0))
            mark_seg(self.via, ln['X1'], ln['Y1'], ln['X2'], ln['Y2'], infl(19.0))
        for (x, y) in vias:
            for l in range(NL):
                mark_circle(self.track[l], x, y, infl(19.0))
            mark_circle(self.via, x, y, infl(26.0))
        self.dirty = True

DV = [(1, 0), (1, 1), (0, 1), (-1, 1), (-1, 0), (-1, -1), (0, -1), (1, -1)]
COST = [G, DIA, G, DIA, G, DIA, G, DIA]
FREE = 8

def cell_of(x, y):
    return (int(round(y / G)) - KJ0) * NX + (int(round(x / G)) - KI0)

def astar(tb, vb, A, B, via_cost=90.0, max_exp=4000000, log=None):
    """A* from pad A to pad B (array-index internals; coordinates are k-indices)."""
    Ax, Ay = A['x'], A['y']
    Bx, By = B['x'], B['y']
    R2 = PADH * PADH
    starts = []
    jc = int(round(Ay / G)); ic = int(round(Ax / G))
    for j in range(jc - 3, jc + 4):
        if j < KJ0 or j > KJ1:
            continue
        for i in range(ic - 3, ic + 4):
            if i < KI0 or i > KI1:
                continue
            x, y = i * G, j * G
            if (x - Ax) ** 2 + (y - Ay) ** 2 <= R2:
                starts.append(((j - KJ0) * NX + (i - KI0), i, j))
    if not starts:
        return None
    goals = set()
    jc = int(round(By / G)); ic = int(round(Bx / G))
    for j in range(jc - 3, jc + 4):
        if j < KJ0 or j > KJ1:
            continue
        for i in range(ic - 3, ic + 4):
            if i < KI0 or i > KI1:
                continue
            x, y = i * G, j * G
            if (x - Bx) ** 2 + (y - By) ** 2 <= R2:
                goals.add((j - KJ0) * NX + (i - KI0))
    if not goals:
        return None
    ggi = Bx / G - KI0      # goal column in ARRAY index space
    ggj = By / G - KJ0
    def h(c):
        jr, ic = divmod(c, NX)
        dx = abs(ic - ggi)
        dy = abs(jr - ggj)
        return G * max(dx, dy) + (DIA - G) * min(dx, dy)
    g = {}
    par = {}
    heap = []
    for (c, i, j) in starts:
        for l in range(NL):
            if tb[l][c] != 0:
                continue
            s = (c * NL + l) * 9 + FREE
            if s not in g:
                g[s] = 0.0
                par[s] = -1
                heapq.heappush(heap, (h(c), 0.0, s))
    best_goal = None
    exp = 0
    t0 = time.time()
    while heap:
        f, gc, s = heapq.heappop(heap)
        if gc > g.get(s, 1e30):
            continue
        exp += 1
        if exp > max_exp:
            break
        d = s % 9
        x = s // 9
        l = x % NL
        c = x // NL
        if c in goals:
            best_goal = s
            break
        if vb[c] == 0:
            for l2 in range(NL):
                if l2 == l:
                    continue
                s2 = (c * NL + l2) * 9 + FREE
                ng = gc + via_cost
                if ng < g.get(s2, 1e30):
                    g[s2] = ng
                    par[s2] = s
                    heapq.heappush(heap, (ng + h(c), ng, s2))
        dirs = range(8) if d == FREE else ((d - 1) % 8, d, (d + 1) % 8)
        tbv = tb[l]
        jr, ic = divmod(c, NX)
        for nd in dirs:
            di, dj = DV[nd]
            ni = ic + di
            nj = jr + dj
            if ni < 0 or ni >= NX or nj < 0 or nj >= NY:
                continue
            nc = c + dj * NX + di
            if tbv[nc] != 0:
                continue
            s2 = (nc * NL + l) * 9 + nd
            ng = gc + COST[nd]
            if ng < g.get(s2, 1e30):
                g[s2] = ng
                par[s2] = s
                heapq.heappush(heap, (ng + h(nc), ng, s2))
    if log is not None:
        log['exp'] = exp
        log['t'] = time.time() - t0
        log['g'] = len(g)
    if best_goal is None:
        return None
    states = []
    s = best_goal
    while s != -1:
        states.append(s)
        s = par[s]
    states.reverse()
    nodes = []
    for s in states:
        d = s % 9
        x = s // 9
        l = x % NL
        c = x // NL
        jr, ic = divmod(c, NX)
        nodes.append((ic + KI0, jr + KJ0, l))
    lines, vias = [], []
    cur_i, cur_j, cur_l = nodes[0]
    cur_dir = None
    for (ni, nj, nl) in nodes[1:]:
        if nl != cur_l:
            vx, vy = cur_i * G, cur_j * G
            if not vias or vias[-1] != (vx, vy):
                vias.append((vx, vy))
            cur_l = nl
            cur_dir = None
            continue
        di = ni - cur_i
        dj = nj - cur_j
        nd = DV.index((di, dj))
        if cur_dir == nd and lines and lines[-1]['Layer'] == cur_l:
            lines[-1]['X2'] = ni * G
            lines[-1]['Y2'] = nj * G
        else:
            lines.append(dict(Layer=cur_l, X1=cur_i * G, Y1=cur_j * G, X2=ni * G, Y2=nj * G))
            cur_dir = nd
        cur_i, cur_j = ni, nj
    return lines, vias
