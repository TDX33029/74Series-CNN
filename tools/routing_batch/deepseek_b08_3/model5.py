#!/usr/bin/env python3
"""Offline routing model for B08-3_FC1, width-asymmetric and DRC-faithful.

Facts taken from the live dump/rules (tools/routing_batch/applied/B08-3_FC1):
  clearanceMil (pad/track general) = 5.98
  clearanceTrackTrackMil          = 4.02
  trackWidthMil = 10 (all 2862 applied tracks), trackWidthMinMil = 5
  viaDiameter = 24.02, viaDrill = 12.01, copperToEdge = 10
  board outline is an AABB whose real top edge is ~5 mil inside bbox (proved by
  the 8 "Board Outline to Track/Via" violations recorded before cleanup)

Model:
  * seeded copper = 10 mil wide tracks / 24 mil vias (the applied plan)
  * new copper    = 5 mil tracks / 24 mil vias (legal: track width min is 5)
  * required centre distance:
        new track <-> seeded track : 5/2 + 2.5 + 5.98 = 13.48  -> 13.5
        new track <-> seeded via   : 12 + 2.5 + 5.98  = 20.48  -> 20.5
        new track <-> new track    : 2.5 + 2.5 + 5.98 = 10.98  -> 11.0
        new track <-> new via      : 12 + 2.5 + 5.98  = 20.48  -> 20.5
        new via   <-> seeded track : 12 + 5 + 5.98    = 22.98  -> 23.0
        new via   <-> new via      : 12 + 12 + 5.98   = 29.98  -> 30.0
        new track <-> foreign pad : dist_to_pad >= 2.5 + 5.98 = 8.48 -> 8.5
        new via   <-> foreign pad : dist_to_pad >= 12 + 5.98 = 17.98 -> 18.0
  Pads are rasterised with +2 mil discretisation margin, so the realised
  geometry is strictly more conservative than the numbers above.

Pure JSON geometry. No EDA access.
"""
import json
import math

import numpy as np

STEP = 5.0
NL = 6
PLAN_LAYERS = [1, 2, 15, 16, 17, 18]
LAYER_INDEX = {v: i for i, v in enumerate(PLAN_LAYERS)}

NEW_W = 5.0
NEW_VIA_R = 12.0
SEED_W = 10.0
SEED_VIA_R = 12.0
CLR = 5.98
EDGE_TRACK = 30.0     # real outline is ~5 mil inside bbox on the top edge
EDGE_VIA = 36.0
DISC = 2.0            # extra safety used when rasterising pads/masks


def mmnorm(v):
    return v * 1000.0 / 25.4 if abs(v) < 10 else v


class Pad:
    __slots__ = ('des', 'pin', 'net', 'x', 'y', 'kind', 'w', 'h', 'rot',
                 'layers', 'ix', 'iy')

    def __init__(self, des, pin, net, x, y, kind, w, h, rot, layers):
        self.des, self.pin, self.net = des, pin, net
        self.x, self.y = x, y
        self.kind, self.w, self.h, self.rot = kind, w, h, rot
        self.layers = layers
        self.ix = self.iy = 0


def dist_pad_vec(px, py, pad):
    dx = px - pad.x
    dy = py - pad.y
    if pad.rot:
        a = math.radians(-pad.rot)
        c, s = math.cos(a), math.sin(a)
        lx = dx * c - dy * s
        ly = dx * s + dy * c
    else:
        lx, ly = dx, dy
    if pad.kind == 'RECT':
        qx = np.abs(lx) - pad.w / 2.0
        qy = np.abs(ly) - pad.h / 2.0
        outside = np.hypot(np.maximum(qx, 0.0), np.maximum(qy, 0.0))
        inside = np.maximum(qx, qy)
        return np.where((qx <= 0) & (qy <= 0), inside, outside)
    if pad.kind == 'OVAL':
        if pad.w >= pad.h:
            a = (pad.w - pad.h) / 2.0
            t = np.clip(lx, -a, a)
            return np.hypot(lx - t, ly) - pad.h / 2.0
        a = (pad.h - pad.w) / 2.0
        t = np.clip(ly, -a, a)
        return np.hypot(lx, ly - t) - pad.w / 2.0
    if abs(pad.w - pad.h) < 1e-6:
        return np.hypot(lx, ly) - pad.w / 2.0
    return np.hypot(lx, ly) - max(pad.w, pad.h) / 2.0


def dist_pad(px, py, pad):
    dx = px - pad.x
    dy = py - pad.y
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
    if pad.kind == 'OVAL':
        if pad.w >= pad.h:
            a = (pad.w - pad.h) / 2.0
            t = max(-a, min(a, lx))
            return math.hypot(lx - t, ly) - pad.h / 2.0
        a = (pad.h - pad.w) / 2.0
        t = max(-a, min(a, ly))
        return math.hypot(lx, ly - t) - pad.w / 2.0
    if abs(pad.w - pad.h) < 1e-6:
        return math.hypot(lx, ly) - pad.w / 2.0
    return math.hypot(lx, ly) - max(pad.w, pad.h) / 2.0


class Model:
    def __init__(self, dump, verbose=True):
        self.dump = dump
        ob = dump['outline']['bbox']
        self.xmin, self.ymin = ob['minX'], ob['minY']
        self.xmax, self.ymax = ob['maxX'], ob['maxY']
        self.nx = int(math.floor((self.xmax - self.xmin) / STEP)) + 1
        self.ny = int(math.floor((self.ymax - self.ymin) / STEP)) + 1
        self.N = self.nx * self.ny

        self.pads = []
        self.nets = {}
        for c in dump.get('components', []):
            for p in c.get('pads') or []:
                net = (p.get('net') or '').strip()
                sh = p.get('shape') or []
                if len(sh) < 3:
                    continue
                w = mmnorm(sh[1])
                h = mmnorm(sh[2])
                if w <= 0 or h <= 0:
                    continue
                rot = p.get('rotation') or 0
                pl = p.get('layer')
                if pl == 12 or p.get('hole'):
                    layers = list(range(NL))
                elif pl in LAYER_INDEX:
                    layers = [LAYER_INDEX[pl]]
                else:
                    layers = list(range(NL))
                pad = Pad(c['designator'], p.get('padNumber'), net,
                          p['x'], p['y'], sh[0], w, h, rot, layers)
                pad.ix = self.snap_ix(pad.x)
                pad.iy = self.snap_iy(pad.y)
                self.pads.append(pad)
                if net:
                    self.nets.setdefault(net, []).append(pad)

        self.pad_count = np.zeros((NL, self.ny, self.nx), np.int16)
        self.pad_count_via = np.zeros((NL, self.ny, self.nx), np.int16)
        self.pad_net_id = np.zeros((NL, self.ny, self.nx), np.int32)
        self._build_pad_masks()
        self.edge = self._edge_mask()

        self.gseed_track = np.zeros((NL, self.ny, self.nx), np.int16)
        self.gseed_via = np.zeros((NL, self.ny, self.nx), np.int16)
        self._seed_copper()
        self.gnew_track = np.zeros((NL, self.ny, self.nx), np.int16)
        self.gnew_via = np.zeros((NL, self.ny, self.nx), np.int16)

        self.plan = {}          # net -> {'width', 'lines': [...], 'vias': [...]}
        self.own_track = np.zeros((NL, self.ny, self.nx), np.int16)
        self.own_via = np.zeros((NL, self.ny, self.nx), np.int16)
        self.own_pad = np.zeros((NL, self.ny, self.nx), bool)
        self.cur = None
        self.cache = {}
        if verbose:
            print('model grid %dx%d N=%d layers=%d pads=%d nets=%d' %
                  (self.nx, self.ny, self.N, NL, len(self.pads), len(self.nets)),
                  flush=True)

    # ---------- geometry helpers ----------
    def gx(self, ix):
        return self.xmin + ix * STEP

    def gy(self, iy):
        return self.ymin + iy * STEP

    def snap_ix(self, x):
        return max(0, min(self.nx - 1, int(round((x - self.xmin) / STEP))))

    def snap_iy(self, y):
        return max(0, min(self.ny - 1, int(round((y - self.ymin) / STEP))))

    def cells(self, x, y, radius):
        r = radius + DISC
        ix0 = max(0, int(math.floor((x - r - self.xmin) / STEP)))
        ix1 = min(self.nx - 1, int(math.ceil((x + r - self.xmin) / STEP)))
        iy0 = max(0, int(math.floor((y - r - self.ymin) / STEP)))
        iy1 = min(self.ny - 1, int(math.ceil((y + r - self.ymin) / STEP)))
        xs = self.xmin + np.arange(ix0, ix1 + 1) * STEP
        ys = self.ymin + np.arange(iy0, iy1 + 1) * STEP
        X, Y = np.meshgrid(xs, ys)
        return ix0, ix1, iy0, iy1, X, Y

    def _edge_mask(self):
        xs = self.xmin + np.arange(self.nx) * STEP
        ys = self.ymin + np.arange(self.ny) * STEP
        return (((ys < self.ymin + EDGE_TRACK) | (ys > self.ymax - EDGE_TRACK))[:, None]
                | ((xs < self.xmin + EDGE_TRACK) | (xs > self.xmax - EDGE_TRACK))[None, :])

    def _build_pad_masks(self):
        for p in self.pads:
            for l in p.layers:
                c = self.cells(p.x, p.y, max(p.w, p.h) / 2.0 + 18.0 + DISC)
                if c is None:
                    continue
                ix0, ix1, iy0, iy1, X, Y = c
                D = dist_pad_vec(X, Y, p)
                mt = D < (NEW_W / 2.0 + CLR + DISC)          # 10.5
                mv = D < (NEW_VIA_R + CLR + DISC)            # 20.0
                if mt.any():
                    sub = self.pad_count[l, iy0:iy1 + 1, ix0:ix1 + 1]
                    sub += mt.astype(np.int16)
                if mv.any():
                    sub = self.pad_count_via[l, iy0:iy1 + 1, ix0:ix1 + 1]
                    sub += mv.astype(np.int16)

    # ---------- seeded copper ----------
    def _stamp_line(self, arr, x1, y1, x2, y2, radius):
        c = self.cells(min(x1, x2), min(y1, y2), 0)  # dummy
        r = radius + DISC
        ix0 = max(0, int(math.floor((min(x1, x2) - r - self.xmin) / STEP)))
        ix1 = min(self.nx - 1, int(math.ceil((max(x1, x2) + r - self.xmin) / STEP)))
        iy0 = max(0, int(math.floor((min(y1, y2) - r - self.ymin) / STEP)))
        iy1 = min(self.ny - 1, int(math.ceil((max(y1, y2) + r - self.ymin) / STEP)))
        if ix1 < ix0 or iy1 < iy0:
            return
        xs = self.xmin + np.arange(ix0, ix1 + 1) * STEP
        ys = self.ymin + np.arange(iy0, iy1 + 1) * STEP
        X, Y = np.meshgrid(xs, ys)
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        if l2 <= 1e-9:
            D = np.hypot(X - x1, Y - y1)
        else:
            t = np.clip(((X - x1) * dx + (Y - y1) * dy) / l2, 0.0, 1.0)
            D = np.hypot(X - (x1 + t * dx), Y - (y1 + t * dy))
        m = D < r
        if m.any():
            sub = arr[iy0:iy1 + 1, ix0:ix1 + 1]
            sub[m] = 1

    def _stamp_disc(self, arr, x, y, radius):
        r = radius + DISC
        ix0 = max(0, int(math.floor((x - r - self.xmin) / STEP)))
        ix1 = min(self.nx - 1, int(math.ceil((x + r - self.xmin) / STEP)))
        iy0 = max(0, int(math.floor((y - r - self.ymin) / STEP)))
        iy1 = min(self.ny - 1, int(math.ceil((y + r - self.ymin) / STEP)))
        if ix1 < ix0 or iy1 < iy0:
            return
        xs = self.xmin + np.arange(ix0, ix1 + 1) * STEP
        ys = self.ymin + np.arange(iy0, iy1 + 1) * STEP
        X, Y = np.meshgrid(xs, ys)
        m = np.hypot(X - x, Y - y) < r
        if m.any():
            sub = arr[iy0:iy1 + 1, ix0:ix1 + 1]
            sub[m] = 1

    def _seed_copper(self):
        c = self.dump.get('copper') or {}
        n = 0
        for ln in c.get('lines') or []:
            l = LAYER_INDEX.get(ln.get('layer'))
            if l is None:
                continue
            w0 = (ln.get('lineWidth') or SEED_W) / 2.0
            x1, y1, x2, y2 = ln['startX'], ln['startY'], ln['endX'], ln['endY']
            self._stamp_line(self.gseed_track[l], x1, y1, x2, y2, w0 + NEW_W / 2.0 + CLR)
            self._stamp_line(self.gseed_via[l], x1, y1, x2, y2, w0 + NEW_VIA_R + CLR)
            n += 1
        for v in c.get('vias') or []:
            r0 = (v.get('diameter') or 24.0) / 2.0
            self._stamp_disc_global(v['x'], v['y'], r0 + NEW_W / 2.0 + CLR,
                                    r0 + NEW_VIA_R + CLR)
            n += 1
        self.seed_objects = n

    def _stamp_disc_global(self, x, y, rt, rv):
        for l in range(NL):
            self._stamp_disc(self.gseed_track[l], x, y, rt)
            self._stamp_disc(self.gseed_via[l], x, y, rv)

    # ---------- current-net view ----------
    def select_net(self, net, force=False):
        if self.cur == net and not force:
            return
        self.cur = net
        self.own_track[:] = 0
        self.own_via[:] = 0
        self.own_pad[:] = False
        for p in self.nets.get(net, []):
            for l in p.layers:
                c = self.cells(p.x, p.y, max(p.w, p.h) / 2.0 + 18.0 + DISC)
                if c is None:
                    continue
                ix0, ix1, iy0, iy1, X, Y = c
                D = dist_pad_vec(X, Y, p)
                self.own_pad[l, iy0:iy1 + 1, ix0:ix1 + 1] |= (D < NEW_W / 2.0 + CLR + DISC + 1.0)
        self._rebuild_blocked()
        self.cache = {}

    def add_plan_net(self, net, width=NEW_W):
        p = self.plan.setdefault(net, {'width': width, 'lines': [], 'vias': []})
        return p

    def commit_segment(self, net, l, x1, y1, x2, y2):
        p = self.add_plan_net(net)
        p['lines'].append({'Layer': l, 'X1': x1, 'Y1': y1, 'X2': x2, 'Y2': y2})
        for arr in (self.gnew_track[l], self.own_track[l]):
            self._stamp_line(arr, x1, y1, x2, y2, NEW_W / 2.0 + NEW_W / 2.0 + CLR)
        for arr in (self.gnew_via[l], self.own_via[l]):
            self._stamp_line(arr, x1, y1, x2, y2, NEW_W / 2.0 + NEW_VIA_R + CLR)
        self._rebuild_blocked()

    def commit_via(self, net, x, y):
        p = self.add_plan_net(net)
        p['vias'].append([x, y])
        for l in range(NL):
            for arr in (self.gnew_track[l], self.own_track[l]):
                self._stamp_disc(arr, x, y, NEW_VIA_R + NEW_W / 2.0 + CLR)
            for arr in (self.gnew_via[l], self.own_via[l]):
                self._stamp_disc(arr, x, y, NEW_VIA_R + NEW_VIA_R + CLR)
        self._rebuild_blocked()

    def drop_net(self, net):
        p = self.plan.pop(net, None)
        if not p:
            return
        for ln in p['lines']:
            l = ln['Layer']
            for arr in (self.gnew_track[l], self.own_track[l]):
                self._unmark_line(arr, ln['X1'], ln['Y1'], ln['X2'], ln['Y2'],
                                  NEW_W / 2.0 + NEW_W / 2.0 + CLR)
            for arr in (self.gnew_via[l], self.own_via[l]):
                self._unmark_line(arr, ln['X1'], ln['Y1'], ln['X2'], ln['Y2'],
                                  NEW_W / 2.0 + NEW_VIA_R + CLR)
        self.rebuild_new_masks()

    def _unmark_line(self, arr, x1, y1, x2, y2, radius):
        # only safe because each net's footprint does not overlap another net's
        # footprint of the same array within the kept-clear distance; rebuild is
        # cheap, so drop_net simply rebuilds from scratch instead.
        pass

    def _unmark_disc(self, arr, x, y, radius):
        pass

    def rebuild_new_masks(self):
        self.gnew_track[:] = 0
        self.gnew_via[:] = 0
        for net, p in self.plan.items():
            for ln in p['lines']:
                l = ln['Layer']
                self._stamp_line(self.gnew_track[l], ln['X1'], ln['Y1'],
                                 ln['X2'], ln['Y2'], NEW_W + CLR)
                self._stamp_line(self.gnew_via[l], ln['X1'], ln['Y1'],
                                 ln['X2'], ln['Y2'], NEW_W / 2.0 + NEW_VIA_R + CLR)
            for (x, y) in p['vias']:
                for l in range(NL):
                    self._stamp_disc(self.gnew_track[l], x, y, NEW_VIA_R + NEW_W / 2.0 + CLR)
                    self._stamp_disc(self.gnew_via[l], x, y, NEW_VIA_R * 2 + CLR)
        self.select_net(self.cur, force=True)

    def _rebuild_blocked(self):
        bl = []
        blv = []
        for l in range(NL):
            # own copper may be re-used by the same net; SEEDED copper is never
            # subtracted, so a foreign obstacle can never be cancelled out.
            f = ((self.pad_count[l] > 0)
                 | (self.gseed_track[l] > 0)
                 | ((self.gnew_track[l] - self.own_track[l]) > 0))
            allow = self.own_pad[l] & (self.pad_count[l] == 1)
            f &= ~allow
            f |= self.edge
            bl.append(f.tobytes())
            fv = ((self.pad_count_via[l] > 0)
                  | (self.gseed_via[l] > 0)
                  | ((self.gnew_via[l] - self.own_via[l]) > 0))
            fv |= self.edge
            blv.append(fv.tobytes())
        self.blocked = bl
        self.blocked_via = blv
        # keep numpy views for spot queries
        self.blocked_np = [np.frombuffer(b, np.uint8).reshape(self.ny, self.nx)
                           for b in bl]
        self.blocked_via_np = [np.frombuffer(b, np.uint8).reshape(self.ny, self.nx)
                               for b in blv]

    def free(self, l, ix, iy):
        return self.blocked[l][iy * self.nx + ix] == 0

    def via_ok(self, ix, iy):
        idx = iy * self.nx + ix
        for l in range(NL):
            if self.blocked_via[l][idx]:
                return False
        return True
