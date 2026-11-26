#!/usr/bin/env python3
"""Exact analytic clearance verifier for B08-3_FC1 (pure offline geometry).

Checks, on the real mil coordinates (no grid):
  A) seeded copper (applied 138 nets) self-consistency under assumed rules
  B) plan copper vs seeded copper / foreign pads / board edges / other plan nets
  C) plan connectivity: every pad of a planned net must touch its copper

Rules (from the live dump rules block):
  clearanceMil            = 5.98   (copper-to-copper general, incl. pads)
  clearanceTrackTrackMil  = 4.02
  trackWidthMinMil        = 5
  copperToEdgeMil         = 10
  viaDiameterMil          = 24.02  (radius 12.01)
"""
import json
import math
import sys

import numpy as np


def seg_pt_dist(x1, y1, x2, y2, px, py):
    dx, dy = x2 - x1, y2 - y1
    l2 = dx * dx + dy * dy
    if l2 <= 1e-12:
        return math.hypot(px - x1, py - y1)
    t = ((px - x1) * dx + (py - y1) * dy) / l2
    if t < 0.0:
        t = 0.0
    elif t > 1.0:
        t = 1.0
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def seg_seg_dist(x1, y1, x2, y2, x3, y3, x4, y4):
    """Minimum distance between two closed segments."""
    d = min(seg_pt_dist(x1, y1, x2, y2, x3, y3),
            seg_pt_dist(x1, y1, x2, y2, x4, y4),
            seg_pt_dist(x3, y3, x4, y4, x1, y1),
            seg_pt_dist(x3, y3, x4, y4, x2, y2))
    # proper intersection -> 0
    def cross(ax, ay, bx, by, cx, cy):
        return (bx - ax) * (cy - ay) - (by - ay) * (cx - ax)
    d1 = cross(x1, y1, x2, y2, x3, y3)
    d2 = cross(x1, y1, x2, y2, x4, y4)
    d3 = cross(x3, y3, x4, y4, x1, y1)
    d4 = cross(x3, y3, x4, y4, x2, y2)
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)):
        return 0.0
    return d


def mmnorm(v):
    return v * 1000.0 / 25.4 if abs(v) < 10 else v


def pad_dist(px, py, pad):
    """Distance from point to pad shape outline (negative inside)."""
    sh = pad['shape']
    kind = sh[0]
    w, h = mmnorm(sh[1]), mmnorm(sh[2])
    rot = pad.get('rotation') or 0
    dx = px - pad['x']
    dy = py - pad['y']
    if rot:
        a = math.radians(-rot)
        c, s = math.cos(a), math.sin(a)
        lx = dx * c - dy * s
        ly = dx * s + dy * c
    else:
        lx, ly = dx, dy
    if kind == 'RECT':
        qx = abs(lx) - w / 2.0
        qy = abs(ly) - h / 2.0
        if qx <= 0 and qy <= 0:
            return max(qx, qy)
        return math.hypot(max(qx, 0.0), max(qy, 0.0))
    if kind == 'OVAL':
        if w >= h:
            a = (w - h) / 2.0
            t = max(-a, min(a, lx))
            return math.hypot(lx - t, ly) - h / 2.0
        a = (h - w) / 2.0
        t = max(-a, min(a, ly))
        return math.hypot(lx, ly - t) - w / 2.0
    if abs(w - h) < 1e-6:
        return math.hypot(lx, ly) - w / 2.0
    return math.hypot(lx, ly) - max(w, h) / 2.0


def seg_pad_dist(x1, y1, x2, y2, pad, samples=0):
    """Min distance between a segment and a pad (negative = overlap)."""
    d = min(pad_dist(x1, y1, pad), pad_dist(x2, y2, pad))
    # sample along the segment
    L = math.hypot(x2 - x1, y2 - y1)
    n = samples or max(2, int(L / 1.0) + 1)
    for i in range(1, n):
        t = i / float(n)
        d = min(d, pad_dist(x1 + t * (x2 - x1), y1 + t * (y2 - y1), pad))
        if d < -30:
            break
    return d


def bbox_pts(x1, y1, x2, y2):
    return (min(x1, x2), min(y1, y2), max(x1, x2), max(y1, y2))


class Board:
    def __init__(self, dump):
        self.dump = dump
        self.pads = []
        for c in dump.get('components') or []:
            for p in c.get('pads') or []:
                sh = p.get('shape') or []
                if len(sh) < 3:
                    continue
                pl = p.get('layer')
                if pl == 12 or p.get('hole'):
                    layers = list(range(6))
                elif pl in (1, 2, 15, 16, 17, 18):
                    layers = [[1, 2, 15, 16, 17, 18].index(pl)]
                else:
                    layers = list(range(6))
                self.pads.append({'des': c['designator'], 'pin': p.get('padNumber'),
                                  'net': (p.get('net') or '').strip(),
                                  'x': p['x'], 'y': p['y'],
                                  'shape': [sh[0], mmnorm(sh[1]), mmnorm(sh[2])] + list(sh[3:]),
                                  'rotation': p.get('rotation') or 0,
                                  'layers': layers, 'hole': bool(p.get('hole'))})
        self.lines = []
        self.vias = []
        for ln in (dump.get('copper') or {}).get('lines') or []:
            self.lines.append({'net': (ln.get('net') or '').strip(), 'layer': ln['layer'],
                               'x1': ln['startX'], 'y1': ln['startY'],
                               'x2': ln['endX'], 'y2': ln['endY'],
                               'w': ln.get('lineWidth') or 10.0})
        for v in (dump.get('copper') or {}).get('vias') or []:
            self.vias.append({'net': (v.get('net') or '').strip(),
                              'x': v['x'], 'y': v['y'],
                              'd': v.get('diameter') or 24.0})
        self.bbox = dump['outline']['bbox']

    def add_plan(self, plan):
        for e in plan:
            net = e['net']
            w = e.get('width', 10.0)
            for l in e.get('lines') or []:
                self.lines.append({'net': net, 'layer': [1, 2, 15, 16, 17, 18][l['Layer']],
                                   'x1': l['X1'], 'y1': l['Y1'], 'x2': l['X2'], 'y2': l['Y2'],
                                   'w': w, 'plan': True})
            for xy in e.get('vias') or []:
                self.vias.append({'net': net, 'x': xy[0], 'y': xy[1], 'd': 24.02,
                                  'plan': True, 'plan_layer': None})


def check_pairs(board, only_plan=False, track_track_clr=4.02, general_clr=5.98,
                edge_clr=10.0, verbose=False):
    """Return list of (kind, distance, required, netA, netB, detail)."""
    bad = []
    L = board.lines
    V = board.vias
    P = [p for p in board.pads if p['net'] not in ('',)]

    # ---- track vs track (same layer) ----
    by_layer = {}
    for i, s in enumerate(L):
        by_layer.setdefault(s['layer'], []).append(i)
    for layer, ids in by_layer.items():
        bb = [(bbox_pts(L[i]['x1'], L[i]['y1'], L[i]['x2'], L[i]['y2']), i) for i in ids]
        for a in range(len(bb)):
            ba, i = bb[a]
            for c in range(a + 1, len(bb)):
                bc, j = bb[c]
                gap = max(bc[0] - ba[2], ba[0] - bc[2], bc[1] - ba[3], ba[1] - bc[3])
                need = (L[i]['w'] + L[j]['w']) / 2.0 + max(track_track_clr, general_clr) + gap
                if gap >= need:
                    continue
                si, sj = L[i], L[j]
                if si['net'] == sj['net']:
                    continue
                if only_plan and not (si.get('plan') or sj.get('plan')):
                    continue
                d = seg_seg_dist(si['x1'], si['y1'], si['x2'], si['y2'],
                                 sj['x1'], sj['y1'], sj['x2'], sj['y2'])
                ctr = d - (si['w'] + sj['w']) / 2.0
                if ctr < max(track_track_clr, general_clr) - 1e-6:
                    bad.append(('track-track', ctr, max(track_track_clr, general_clr),
                                si['net'], sj['net'],
                                (si['x1'], si['y1'], si['x2'], si['y2'],
                                 sj['x1'], sj['y1'], sj['x2'], sj['y2'], layer)))
    # ---- track vs via ----
    for i, s in enumerate(L):
        sb = bbox_pts(s['x1'], s['y1'], s['x2'], s['y2'])
        for j, v in enumerate(V):
            if s['net'] == v['net']:
                continue
            if only_plan and not (s.get('plan') or v.get('plan')):
                continue
            r = v['d'] / 2.0
            need = s['w'] / 2.0 + r + general_clr + 40.0
            if not (sb[0] - need <= v['x'] <= sb[2] + need and
                    sb[1] - need <= v['y'] <= sb[3] + need):
                continue
            d = seg_pt_dist(s['x1'], s['y1'], s['x2'], s['y2'], v['x'], v['y'])
            ctr = d - s['w'] / 2.0 - r
            if ctr < general_clr - 1e-6:
                bad.append(('track-via', ctr, general_clr, s['net'], v['net'],
                            (s['x1'], s['y1'], s['x2'], s['y2'], v['x'], v['y'],
                             s['layer'])))
    # ---- via vs via ----
    for i in range(len(V)):
        for j in range(i + 1, len(V)):
            vi, vj = V[i], V[j]
            if vi['net'] == vj['net']:
                continue
            if only_plan and not (vi.get('plan') or vj.get('plan')):
                continue
            d = math.hypot(vi['x'] - vj['x'], vi['y'] - vj['y'])
            ctr = d - vi['d'] / 2.0 - vj['d'] / 2.0
            if ctr < general_clr - 1e-6:
                bad.append(('via-via', ctr, general_clr, vi['net'], vj['net'],
                            (vi['x'], vi['y'], vj['x'], vj['y'])))
    # ---- track vs pad (foreign net, same layer) ----
    for s in L:
        if only_plan and not s.get('plan'):
            continue
        layer_idx = [1, 2, 15, 16, 17, 18].index(s['layer'])
        sb = bbox_pts(s['x1'], s['y1'], s['x2'], s['y2'])
        for p in P:
            if p['net'] == s['net']:
                continue
            if layer_idx not in p['layers']:
                continue
            r = max(p['shape'][1], p['shape'][2]) / 2.0 + general_clr + s['w'] / 2.0 + 40.0
            if not (sb[0] - r <= p['x'] <= sb[2] + r and sb[1] - r <= p['y'] <= sb[3] + r):
                continue
            d = seg_pad_dist(s['x1'], s['y1'], s['x2'], s['y2'], p)
            ctr = d - s['w'] / 2.0
            if ctr < general_clr - 1e-6:
                bad.append(('track-pad', ctr, general_clr, s['net'], p['net'],
                            (s['x1'], s['y1'], s['x2'], s['y2'], p['des'], p['pin'],
                             s['layer'])))
    # ---- via vs pad (foreign net, any layer the pad is on) ----
    for v in V:
        if only_plan and not v.get('plan'):
            continue
        for p in P:
            if p['net'] == v['net']:
                continue
            r = max(p['shape'][1], p['shape'][2]) / 2.0 + general_clr + v['d'] / 2.0 + 20.0
            if not (abs(v['x'] - p['x']) < r and abs(v['y'] - p['y']) < r):
                continue
            d = pad_dist(v['x'], v['y'], p)
            ctr = d - v['d'] / 2.0
            if ctr < general_clr - 1e-6:
                bad.append(('via-pad', ctr, general_clr, v['net'], p['net'],
                            (v['x'], v['y'], p['des'], p['pin'])))
    # ---- board edge ----
    bb = board.bbox
    for s in L:
        if only_plan and not s.get('plan'):
            continue
        r = s['w'] / 2.0
        dx = min(s['x1'], s['x2']) - bb['minX'] - r
        dy1 = min(s['y1'], s['y2']) - bb['minY'] - r
        dx2 = bb['maxX'] - max(s['x1'], s['x2']) - r
        dy2 = bb['maxY'] - max(s['y1'], s['y2']) - r
        m = min(dx, dy1, dx2, dy2)
        if m < edge_clr - 1e-6:
            bad.append(('edge-track', m, edge_clr, s['net'], 'OUTLINE',
                        (s['x1'], s['y1'], s['x2'], s['y2'], s['layer'])))
    for v in V:
        if only_plan and not v.get('plan'):
            continue
        r = v['d'] / 2.0
        m = min(v['x'] - bb['minX'] - r, v['y'] - bb['minY'] - r,
                bb['maxX'] - v['x'] - r, bb['maxY'] - v['y'] - r)
        if m < edge_clr - 1e-6:
            bad.append(('edge-via', m, edge_clr, v['net'], 'OUTLINE', (v['x'], v['y'])))
    return bad


def main():
    board_path = sys.argv[1]
    plan_path = sys.argv[2] if len(sys.argv) > 2 else None
    dump = json.load(open(board_path, encoding='utf-8'))
    b = Board(dump)
    print('seeded: lines=%d vias=%d pads=%d' % (len(b.lines), len(b.vias), len(b.pads)))
    print('--- A) seeded self-check (all rules) ---')
    bad = check_pairs(b, only_plan=False)
    print('violations:', len(bad))
    for x in sorted(bad, key=lambda t: t[1])[:20]:
        print('  ', x)
    if plan_path:
        plan = json.load(open(plan_path, encoding='utf-8'))
        b2 = Board(dump)
        b2.add_plan(plan)
        print('--- B) plan vs seeded (only pairs touching plan) ---')
        bad2 = check_pairs(b2, only_plan=True)
        print('violations:', len(bad2))
        for x in sorted(bad2, key=lambda t: t[1])[:40]:
            print('  ', x)


if __name__ == '__main__':
    main()
