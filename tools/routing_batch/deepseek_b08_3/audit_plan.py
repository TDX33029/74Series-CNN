#!/usr/bin/env python3
"""Exact connectivity + clearance audit of a plan against the applied copper.

Pure offline geometry (mil coordinates, no grid):
  1. every planned net must have all its pads electrically joined by the plan's
     own segments/vias (union-find over touching copper),
  2. every planned net must touch each of its pads (endpoint inside pad),
  3. clearance audit vs the 138 applied nets, foreign pads, board edge, and
     between different planned nets (5.98 mil general / 4.02 track-track,
     new tracks 5 mil, vias 24.02 mil).

Usage: python -I audit_plan.py <board.json> <plan.json> [report.json]
"""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import verify5


def dist_pt_seg(px, py, x1, y1, x2, y2):
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 <= 1e-12:
        return math.hypot(px - x1, py - y1)
    t = ((px - x1) * dx + (py - y1) * dy) / l2
    t = max(0.0, min(1.0, t))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def seg_gap(a, b):
    return verify5.seg_seg_dist(a[0], a[1], a[2], a[3], b[0], b[1], b[2], b[3])


class DSU:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, a):
        while self.p[a] != a:
            self.p[a] = self.p[self.p[a]]
            a = self.p[a]
        return a

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


def audit(dump, plan, clr=5.98, tt_clr=4.02, edge=10.0, verbose=True):
    board = verify5.Board(dump)
    pads_by_net = {}
    for p in board.pads:
        if p['net']:
            pads_by_net.setdefault(p['net'], []).append(p)
    seeded_lines = list(board.lines)
    seeded_vias = list(board.vias)
    LAY = [1, 2, 15, 16, 17, 18]

    result = {'nets': {}, 'clearance': [], 'connectivity_fail': [],
              'pad_touch_fail': [], 'summary': {}}

    plan_items = {}
    for e in plan:
        net = e['net']
        w = float(e.get('width') or 5.0)
        segs = []
        for l in e.get('lines') or []:
            segs.append({'layer': LAY[l['Layer']], 'x1': l['X1'], 'y1': l['Y1'],
                         'x2': l['X2'], 'y2': l['Y2'], 'w': w})
        vias = [{'x': v[0], 'y': v[1], 'd': 24.02} for v in e.get('vias') or []]
        plan_items[net] = (segs, vias)

    # ---------- 1/2: connectivity and pad touch ----------
    for net, (segs, vias) in plan_items.items():
        pads = pads_by_net.get(net, [])
        n = len(segs) + len(vias) + len(pads)
        dsu = DSU(n)
        # segment-segment: touch if gap <= w/2+w/2 (same layer)
        for i in range(len(segs)):
            si = segs[i]
            for j in range(i + 1, len(segs)):
                sj = segs[j]
                if si['layer'] != sj['layer']:
                    continue
                if seg_gap((si['x1'], si['y1'], si['x2'], si['y2']),
                           (sj['x1'], sj['y1'], sj['x2'], sj['y2'])) > (si['w'] + sj['w']) / 2 + 1e-6:
                    continue
                dsu.union(i, j)
            # vias join all layers at the point
            for k, v in enumerate(vias, start=len(segs)):
                if dist_pt_seg(v['x'], v['y'], si['x1'], si['y1'],
                               si['x2'], si['y2']) <= si['w'] / 2 + v['d'] / 2 + 1e-6:
                    dsu.union(i, k)
        base = len(segs) + len(vias)
        touch = []
        for pi, p in enumerate(pads):
            node = base + pi
            hit = False
            for i, s in enumerate(segs):
                if s['layer'] not in [LAY[l] for l in p['layers']]:
                    continue
                if verify5.seg_pad_dist(s['x1'], s['y1'], s['x2'], s['y2'], p,
                                        samples=200) <= s['w'] / 2 + 1e-6:
                    dsu.union(i, node)
                    hit = True
            for k, v in enumerate(vias, start=len(segs)):
                if verify5.pad_dist(v['x'], v['y'], p) <= v['d'] / 2 + 1e-6:
                    dsu.union(k, node)
                    hit = True
            # pad-pad overlap through the pad shape itself is impossible for
            # different nets; same-net pads touching count separately below
            touch.append({'pad': '%s.%s' % (p['des'], p['pin']), 'touched': hit})
            if not hit:
                result['pad_touch_fail'].append({'net': net,
                                                 'pad': '%s.%s' % (p['des'], p['pin'])})
        roots = set()
        for i in range(len(segs)):
            roots.add(dsu.find(i))
        for k in range(len(segs), len(segs) + len(vias)):
            roots.add(dsu.find(k))
        pad_roots = set()
        for pi in range(len(pads)):
            pad_roots.add(dsu.find(base + pi))
        connected = (len(pad_roots) <= 1) or (len(roots & pad_roots) == 1 and len(pad_roots) == 1)
        # all pads in one component AND that component contains copper
        all_same = len(pad_roots) <= 1
        has_copper = bool(roots & pad_roots) or not pads
        if not (all_same and has_copper):
            result['connectivity_fail'].append({'net': net,
                                                'pad_roots': len(pad_roots),
                                                'copper_roots': len(roots),
                                                'pads': touch})
        result['nets'][net] = {'segments': len(segs), 'vias': len(vias),
                               'pads': len(pads), 'pad_roots': len(pad_roots),
                               'connected': bool(all_same and has_copper),
                               'length': round(sum(math.hypot(s['x2'] - s['x1'],
                                                              s['y2'] - s['y1'])
                                                   for s in segs), 2)}

    # ---------- 3: clearance ----------
    full = verify5.Board(dump)
    full.add_plan(plan)
    bad = verify5.check_pairs(full, only_plan=True, track_track_clr=tt_clr,
                              general_clr=clr, edge_clr=edge)
    result['clearance'] = [list(x) for x in bad]
    result['summary'] = {
        'planned_nets': len(plan_items),
        'connected_ok': sum(1 for v in result['nets'].values() if v['connected']),
        'connectivity_fail': len(result['connectivity_fail']),
        'pad_touch_fail': len(result['pad_touch_fail']),
        'clearance_violations': len(bad),
        'segments': sum(v['segments'] for v in result['nets'].values()),
        'vias': sum(v['vias'] for v in result['nets'].values()),
        'length': round(sum(v['length'] for v in result['nets'].values()), 2),
    }
    return result


def main():
    dump = json.load(open(sys.argv[1], encoding='utf-8'))
    plan = json.load(open(sys.argv[2], encoding='utf-8'))
    res = audit(dump, plan)
    s = res['summary']
    print('planned nets      : %d' % s['planned_nets'])
    print('connected (all pad): %d' % s['connected_ok'])
    print('connectivity fail : %d' % s['connectivity_fail'])
    print('pad-touch fail    : %d' % s['pad_touch_fail'])
    print('clearance viol.   : %d' % s['clearance_violations'])
    print('segments / vias   : %d / %d' % (s['segments'], s['vias']))
    print('total length mil  : %.1f' % s['length'])
    if res['connectivity_fail']:
        print('\nconnectivity failures:')
        for x in res['connectivity_fail'][:40]:
            print('  ', x['net'], 'pad_roots=%d copper_roots=%d' %
                  (x['pad_roots'], x['copper_roots']))
    if res['clearance']:
        print('\nclearance violations:')
        for x in sorted(res['clearance'], key=lambda t: t[1])[:40]:
            print('  ', x)
    if len(sys.argv) > 3:
        json.dump(res, open(sys.argv[3], 'w', encoding='utf-8'),
                  ensure_ascii=False, indent=1)
        print('\nreport ->', sys.argv[3])
    return 0 if (not res['connectivity_fail'] and not res['clearance']
                 and not res['pad_touch_fail']) else 1


if __name__ == '__main__':
    sys.exit(main())
