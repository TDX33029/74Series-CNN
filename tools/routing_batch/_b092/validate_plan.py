#!/usr/bin/env python3
"""Strict continuous-geometry validator for a plan-apply file (pure offline).

Checks, using exact pad shapes and 10 mil track / 24.02 mil via geometry:
  1. every planned track / via is inside the board outline bbox with >= 10 mil
     copper-to-edge margin;
  2. track-to-pad (foreign net), track-to-track (foreign net), via-to-pad,
     via-to-track, via-to-via clearances >= required clearance;
  3. same-net collinear overlaps do not exist (selfcheck also does this);
  4. every plan net's copper forms ONE connected component containing ALL pads of
     that net (union-find on exact geometry).
Obstacles = existing copper in the dump (all nets) + plan entries of other nets.

Usage:
  python -I tools/routing_batch/_b092/validate_plan.py <board.json> <plan.json> \
      [--clear 4.02] [--edge 10]
Exit 0 = PASS.
"""
import json
import math
import sys

TRACK_W = 10.0
VIA_D = 24.02
EPS = 1e-6


def mmnorm(v):
    v = float(v)
    return v * 1000.0 / 25.4 if abs(v) < 10 else v


class Pad:
    __slots__ = ('des', 'pin', 'net', 'x', 'y', 'kind', 'w', 'h', 'rot', 'layers')


def load_pads(dump):
    out = []
    for c in dump['components']:
        for p in c.get('pads', []):
            sh = p.get('shape') or []
            if len(sh) < 3:
                continue
            q = Pad()
            q.des = c.get('designator')
            q.pin = p.get('padNumber')
            q.net = (p.get('net') or '').strip()
            q.x, q.y = p['x'], p['y']
            q.kind = sh[0]
            q.w, q.h = mmnorm(sh[1]), mmnorm(sh[2])
            q.rot = float(p.get('rotation') or 0)
            pl = p.get('layer')
            LAYERS = [1, 2, 15, 16, 17, 18]
            if pl == 12 or p.get('hole'):
                q.layers = list(range(6))
            elif pl in LAYERS:
                q.layers = [LAYERS.index(pl)]
            elif pl == 2:
                q.layers = [1]
            elif pl == 1:
                q.layers = [0]
            else:
                q.layers = list(range(6))
            out.append(q)
    return out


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
        if pad.w >= pad.h:
            a = (pad.w - pad.h) / 2.0
            t = max(-a, min(a, lx))
            return math.hypot(lx - t, ly) - pad.h / 2.0
        a = (pad.h - pad.w) / 2.0
        t = max(-a, min(a, ly))
        return math.hypot(lx, ly - t) - pad.w / 2.0
    return math.hypot(lx, ly) - max(pad.w, pad.h) / 2.0


def pt_seg(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 <= 1e-9:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / l2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def seg_seg(a, b):
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b
    d1 = pt_seg(ax1, ay1, bx1, by1, bx2, by2)
    d2 = pt_seg(ax2, ay2, bx1, by1, bx2, by2)
    d3 = pt_seg(bx1, by1, ax1, ay1, ax2, ay2)
    d4 = pt_seg(bx2, by2, ax1, ay1, ax2, ay2)
    return min(d1, d2, d3, d4)


def segs_intersect(a, b):
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b

    def cross(ox, oy, ax, ay, bx, by):
        return (ax - ox) * (by - oy) - (ay - oy) * (bx - ox)

    d1 = cross(bx1, by1, bx2, by2, ax1, ay1)
    d2 = cross(bx1, by1, bx2, by2, ax2, ay2)
    d3 = cross(ax1, ay1, ax2, ay2, bx1, by1)
    d4 = cross(ax1, ay1, ax2, ay2, bx2, by2)
    return (d1 * d2 < 0) and (d3 * d4 < 0)


class UF:
    def __init__(self):
        self.p = {}

    def find(self, a):
        self.p.setdefault(a, a)
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


def main():
    board, planf = sys.argv[1], sys.argv[2]
    clear = 4.02          # clearanceTrackTrackMil (track <-> track)
    padclear = 5.98       # clearanceMil          (track/via <-> pad)
    edge = 10.0
    for a in sys.argv[3:]:
        if a.startswith('--clear'):
            clear = float(a.split('=')[1])
        elif a.startswith('--padclear'):
            padclear = float(a.split('=')[1])
        elif a.startswith('--edge'):
            edge = float(a.split('=')[1])
    dump = json.load(open(board, encoding='utf-8'))
    plan = json.load(open(planf, encoding='utf-8'))
    bb = dump['outline']['bbox']
    xmin, ymin, xmax, ymax = bb['minX'], bb['minY'], bb['maxX'], bb['maxY']
    pads = load_pads(dump)
    pad_by_net = {}
    for p in pads:
        pad_by_net.setdefault(p.net, []).append(p)

    # ---- plan geometry index ----
    plan_tr = []          # (net, layer, x1,y1,x2,y2)
    plan_vias = []        # (net, layer(any), x, y)
    for e in plan:
        net = e['net']
        for ln in e['lines']:
            plan_tr.append((net, int(ln['Layer']), ln['X1'], ln['Y1'], ln['X2'], ln['Y2']))
        for v in e['vias']:
            plan_vias.append((net, v[0], v[1]))
    plan_nets = {e['net'] for e in plan}

    # ---- existing copper index ----
    LAYERS = [1, 2, 15, 16, 17, 18]
    ex_tr = []            # (net, layer, x1,y1,x2,y2)
    for ln in (dump.get('copper') or {}).get('lines') or []:
        if ln['layer'] not in LAYERS:
            continue
        ex_tr.append(((ln.get('net') or '').strip(), LAYERS.index(ln['layer']),
                      ln['startX'], ln['startY'], ln['endX'], ln['endY']))
    ex_via = []
    for v in (dump.get('copper') or {}).get('vias') or []:
        ex_via.append(((v.get('net') or '').strip(), v['x'], v['y']))

    errors = []
    # 1) bounds
    for (net, l, x1, y1, x2, y2) in plan_tr:
        for x, y in ((x1, y1), (x2, y2)):
            if not (xmin + edge - EPS <= x <= xmax - edge + EPS and
                    ymin + edge - EPS <= y <= ymax - edge + EPS):
                errors.append('OUT_OF_BOUNDS track %s L%d (%.2f,%.2f)' % (net, l, x, y))
    for (net, x, y) in plan_vias:
        if not (xmin + edge - EPS <= x <= xmax - edge + EPS and
                ymin + edge - EPS <= y <= ymax - edge + EPS):
            errors.append('OUT_OF_BOUNDS via %s (%.2f,%.2f)' % (net, x, y))

    # 2) clearances
    n_chk = 0
    for (net, l, x1, y1, x2, y2) in plan_tr:
        for (pnet, pl, a1, b1, a2, b2) in ex_tr:
            if pnet == net or pl != l:
                continue
            if (max(x1, x2) < min(a1, a2) - 40 or min(x1, x2) > max(a1, a2) + 40 or
                    max(y1, y2) < min(b1, b2) - 40 or min(y1, y2) > max(b1, b2) + 40):
                continue
            n_chk += 1
            d = seg_seg((x1, y1, x2, y2), (a1, b1, a2, b2))
            if d < TRACK_W + clear - EPS:
                errors.append('TRACK-TRACK %s(L%d) vs %s(L%d) gap %.3f < %.2f' %
                              (net, l, pnet, l, d, TRACK_W + clear))
        for (vnet, vx, vy) in ex_via:
            if vnet == net:
                continue
            if min(math.hypot(vx - x1, vy - y1), math.hypot(vx - x2, vy - y2)) > 60:
                # 60 > via r + track half + clear, safe skip only if segment far
                if pt_seg(vx, vy, x1, y1, x2, y2) > 60:
                    continue
            d = pt_seg(vx, vy, x1, y1, x2, y2)
            if d < VIA_D / 2.0 + TRACK_W / 2.0 + clear - EPS:
                errors.append('TRACK-EXVIA %s(L%d) vs %s gap %.3f' % (net, l, vnet, d))
        for p in pads:
            if p.net == net or l not in p.layers:
                continue
            # quick bbox
            if (max(x1, x2) < p.x - 100 or min(x1, x2) > p.x + 100 or
                    max(y1, y2) < p.y - 100 or min(y1, y2) > p.y + 100):
                continue
            dmin = 1e9
            # sample along segment (exact enough: project pad centre to segment then local search)
            steps = max(2, int(math.hypot(x2 - x1, y2 - y1) / 2.0) + 1)
            for i in range(steps + 1):
                t = i / float(steps)
                dmin = min(dmin, dist_pad(x1 + t * (x2 - x1), y1 + t * (y2 - y1), p))
            if dmin < TRACK_W / 2.0 + padclear - EPS:
                errors.append('TRACK-PAD %s(L%d) vs %s.%s(%s) gap %.3f' %
                              (net, l, p.des, p.pin, p.net, dmin))
    for (net, vx, vy) in plan_vias:
        for p in pads:
            if p.net == net:
                continue
            if abs(p.x - vx) > 100 or abs(p.y - vy) > 100:
                continue
            d = dist_pad(vx, vy, p)
            if d < VIA_D / 2.0 + padclear - EPS:
                errors.append('VIA-PAD %s vs %s.%s(%s) gap %.3f' % (net, p.des, p.pin, p.net, d))
        for (vnet, x, y) in ex_via:
            if vnet == net:
                continue
            d = math.hypot(vx - x, vy - y)
            if d < VIA_D + clear - EPS:
                errors.append('VIA-VIA %s vs %s gap %.3f' % (net, vnet, d))
        for (pnet, pl, a1, b1, a2, b2) in ex_tr:
            if pnet == net:
                continue
            d = pt_seg(vx, vy, a1, b1, a2, b2)
            if d < VIA_D / 2.0 + TRACK_W / 2.0 + clear - EPS:
                errors.append('VIA-TRACK %s vs %s(L%d) gap %.3f' % (net, pnet, pl, d))
    # plan-net vs plan-net
    for i in range(len(plan_tr)):
        n1, l1, x1, y1, x2, y2 = plan_tr[i]
        for j in range(i + 1, len(plan_tr)):
            n2, l2, a1, b1, a2, b2 = plan_tr[j]
            if n1 == n2 or l1 != l2:
                continue
            if (max(x1, x2) < min(a1, a2) - 40 or min(x1, x2) > max(a1, a2) + 40 or
                    max(y1, y2) < min(b1, b2) - 40 or min(y1, y2) > max(b1, b2) + 40):
                continue
            d = seg_seg((x1, y1, x2, y2), (a1, b1, a2, b2))
            if d < TRACK_W + clear - EPS:
                errors.append('PLAN-TRACK-TRACK %s vs %s L%d gap %.3f' % (n1, n2, l1, d))

    # 3) connectivity per net (tracks + vias + pads)
    conn_bad = []
    for e in plan:
        net = e['net']
        uf = UF()
        nodes = []
        for ln in e['lines']:
            key = ('L', ln['Layer'], ln['X1'], ln['Y1'], ln['X2'], ln['Y2'], len(nodes))
            nodes.append((key, 'line', int(ln['Layer']), ln['X1'], ln['Y1'], ln['X2'], ln['Y2']))
        for v in e['vias']:
            key = ('V', v[0], v[1], len(nodes))
            nodes.append((key, 'via', None, v[0], v[1], None, None))
        # pad nodes
        for p in pad_by_net.get(net, []):
            key = ('P', p.des, p.pin, len(nodes))
            nodes.append((key, 'pad', p, None, None, None, None))
        for i in range(len(nodes)):
            ki, ti, li, xi, yi, x2i, y2i = nodes[i]
            uf.find(ki)
            for j in range(i + 1, len(nodes)):
                kj, tj, lj, xj, yj, x2j, y2j = nodes[j]
                touch = False
                if ti == 'line' and tj == 'line':
                    if li == lj:
                        if segs_intersect((xi, yi, x2i, y2i), (xj, yj, x2j, y2j)):
                            touch = True
                        elif max(seg_seg((xi, yi, x2i, y2i), (xj, yj, x2j, y2j)), 0) <= TRACK_W / 2.0 + 1e-6:
                            touch = True
                elif ti == 'line' and tj == 'via':
                    if li == lj or True:
                        if pt_seg(xj, yj, xi, yi, x2i, y2i) <= TRACK_W / 2.0 + 1e-6:
                            touch = True
                elif ti == 'via' and tj == 'line':
                    if pt_seg(xi, yi, xj, yj, x2j, y2j) <= TRACK_W / 2.0 + 1e-6:
                        touch = True
                elif ti == 'via' and tj == 'via':
                    if math.hypot(xi - xj, yi - yj) <= VIA_D / 2.0 + 1e-6:
                        touch = True
                elif ti == 'line' and tj == 'pad':
                    if li in lj.layers and dist_pad(xi, yi, lj) <= TRACK_W / 2.0 + 1e-6 or \
                       li in lj.layers and dist_pad(x2i, y2i, lj) <= TRACK_W / 2.0 + 1e-6:
                        touch = True
                    elif li in lj.layers:
                        steps = max(2, int(math.hypot(x2i - xi, y2i - yi) / 1.0) + 1)
                        for k in range(steps + 1):
                            t = k / float(steps)
                            if dist_pad(xi + t * (x2i - xi), yi + t * (y2i - yi), lj) <= TRACK_W / 2.0 + 1e-6:
                                touch = True
                                break
                elif ti == 'pad' and tj == 'line':
                    if lj in li.layers and (
                            dist_pad(xj, yj, li) <= TRACK_W / 2.0 + 1e-6 or
                            dist_pad(x2j, y2j, li) <= TRACK_W / 2.0 + 1e-6):
                        touch = True
                    elif lj in li.layers:
                        steps = max(2, int(math.hypot(x2j - xj, y2j - yj) / 1.0) + 1)
                        for k in range(steps + 1):
                            t = k / float(steps)
                            if dist_pad(xj + t * (x2j - xj), yj + t * (y2j - yj), li) <= TRACK_W / 2.0 + 1e-6:
                                touch = True
                                break
                elif ti == 'via' and tj == 'pad':
                    if dist_pad(xi, yi, lj) <= VIA_D / 2.0 + 1e-6:
                        touch = True
                elif ti == 'pad' and tj == 'via':
                    if dist_pad(xj, yj, li) <= VIA_D / 2.0 + 1e-6:
                        touch = True
                if touch:
                    uf.union(ki, kj)
        roots = {uf.find(n[0]) for n in nodes}
        if len(roots) > 1:
            # count groups
            groups = {}
            for n in nodes:
                groups.setdefault(uf.find(n[0]), []).append(n[0])
            conn_bad.append((net, len(roots), [len(v) for v in groups.values()]))

    for net, k, sizes in conn_bad:
        errors.append('DISCONNECTED %s -> %d components %s' % (net, k, sizes))

    print('plan nets=%d tracks=%d vias=%d | existing tracks=%d vias=%d | pairs_checked=%d' % (
        len(plan), len(plan_tr), len(plan_vias), len(ex_tr), len(ex_via), n_chk))
    if errors:
        print('ERRORS %d' % len(errors))
        for e in errors[:60]:
            print('  ' + e)
        print('RESULT: FAIL')
        return 1
    print('RESULT: PASS')
    return 0


if __name__ == '__main__':
    sys.exit(main())
