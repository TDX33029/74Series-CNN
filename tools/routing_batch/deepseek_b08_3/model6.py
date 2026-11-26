#!/usr/bin/env python3
"""Offline routing model for B08-3_FC1 (width-asymmetric, soft obstacles).

Facts from the live dump rules (tools/routing_batch/applied/B08-3_FC1):
  clearanceMil           = 5.98     <- binding rule (seeded copper is DRC-clean
                                       at >= 6 mil track-track spacing)
  trackWidthMil          = 10       (all 2862 applied tracks are 10 mil)
  trackWidthMinMil       = 5        (new tracks may be 5 mil)
  viaDiameterMil         = 24.02, viaDrillMil = 12.01
  copperToEdgeMil        = 10
The outline is an AABB whose real top edge is ~5 mil inside bbox (proved by the
8 'Board Outline to Track/Via' violations seen in _final_chunks_drc.json).

Mask thresholds (centre distance from new 5 mil / 24 mil objects):
  new track <-> pad copper       >= 2.5 + 5.98 =  8.48   (rasterised at 10.48)
  new via   <-> pad copper       >= 12  + 5.98 = 17.98   (rasterised at 19.98)
  new track <-> seeded track     >= 2.5 + 5 + 5.98 = 13.48 (13.48 realised)
  new via   <-> seeded track     >= 12  + 5 + 5.98 = 22.98
  new track <-> new track        >= 2.5 + 2.5 + 5.98 = 10.98
  new via   <-> new track        >= 12  + 2.5 + 5.98 = 20.48
  new via   <-> new via          >= 12  + 12  + 5.98 = 29.98
Every rasterisation adds DISC=2 mil, so realised geometry is stricter than the
numbers above.  Pure JSON geometry, no EDA access.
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
CLR = 5.98          # general copper clearance: pad<->copper, via<->copper
CLR_TT = 4.02       # clearanceTrackTrackMil from the live rules block
DISC = 2.0
EDGE_TRACK = 30.0
EDGE_VIA = 36.0


def mmnorm(v):
    return v * 1000.0 / 25.4 if abs(v) < 10 else v


class Pad:
    __slots__ = ('des', 'pin', 'net', 'x', 'y', 'kind', 'w', 'h', 'rot',
                 'layers', 'ix', 'iy', 'hole')

    def __init__(self, des, pin, net, x, y, kind, w, h, rot, layers, hole):
        self.des, self.pin, self.net = des, pin, net
        self.x, self.y = x, y
        self.kind, self.w, self.h, self.rot = kind, w, h, rot
        self.layers = layers
        self.hole = hole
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
        self.shape = (NL, self.ny, self.nx)

        self.pads = []
        self.nets = {}
        self.net_names = []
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
                hole = bool(p.get('hole'))
                if pl == 12 or hole:
                    layers = list(range(NL))
                elif pl in LAYER_INDEX:
                    layers = [LAYER_INDEX[pl]]
                else:
                    layers = list(range(NL))
                pad = Pad(c['designator'], p.get('padNumber'), net,
                          p['x'], p['y'], sh[0], w, h, rot, layers, hole)
                pad.ix = self.snap_ix(pad.x)
                pad.iy = self.snap_iy(pad.y)
                assert 0 <= pad.ix < self.nx and 0 <= pad.iy < self.ny, (pad.des, pad.pin, pad.x, pad.y)
                self.pads.append(pad)
                if net:
                    self.nets.setdefault(net, []).append(pad)
        for name in self.nets:
            if name not in self.net_names:
                self.net_names.append(name)
        self.net_id = {n: i + 1 for i, n in enumerate(self.net_names)}

        self.edge = self._edge_mask()
        self.pad_count = np.zeros(self.shape, np.int16)
        self.pad_count_via = np.zeros(self.shape, np.int16)
        self.pad_owner = np.zeros(self.shape, np.int16)
        self.pad_dist_new_track = np.full(self.shape, 1e6, np.float32)
        self._build_pad_masks()

        self.seed_track = np.zeros(self.shape, np.int16)
        self.seed_via = np.zeros(self.shape, np.int16)
        self._seed_copper()

        self.own_cnt_t = np.zeros(self.shape, np.int16)
        self.own_cnt_v = np.zeros(self.shape, np.int16)
        self._own_cache = {}
        self.new_owner_track = np.zeros(self.shape, np.int16)
        self.new_owner_via = np.zeros(self.shape, np.int16)
        # via obstacles for 5 mil tracks: a via is a 24 mil disc on every layer,
        # so a track must stay (12 + 2.5 + 5.98) = 20.48 mil from it.  Seeded
        # vias are stamped into this grid once; planned vias when committed.
        self.via_block = np.zeros(self.shape, np.int16)
        self._seed_via_owners()
        self.plan = {}
        self.cur = None

        if verbose:
            print('model grid %dx%d N=%d layers=%d pads=%d nets=%d seed=%d' %
                  (self.nx, self.ny, self.N, NL, len(self.pads),
                   len(self.nets), getattr(self, 'seed_objects', 0)), flush=True)

    # ---------- helpers ----------
    def gx(self, ix):
        return self.xmin + ix * STEP

    def gy(self, iy):
        return self.ymin + iy * STEP

    def snap_ix(self, x):
        return max(0, min(self.nx - 1, int(round((x - self.xmin) / STEP))))

    def snap_iy(self, y):
        return max(0, min(self.ny - 1, int(round((y - self.ymin) / STEP))))

    def _window(self, x, y, radius):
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
            oid = self.net_id.get(p.net, 0)
            for l in p.layers:
                c = self._window(p.x, p.y, max(p.w, p.h) / 2.0 + 18.0)
                if c is None:
                    continue
                ix0, ix1, iy0, iy1, X, Y = c
                D = dist_pad_vec(X, Y, p)
                mt = D < (NEW_W / 2.0 + CLR + DISC)
                mv = D < (NEW_VIA_R + CLR + DISC)
                if mt.any():
                    self.pad_count[l, iy0:iy1 + 1, ix0:ix1 + 1] += mt.astype(np.int16)
                if mv.any():
                    self.pad_count_via[l, iy0:iy1 + 1, ix0:ix1 + 1] += mv.astype(np.int16)
                if oid:
                    sub = self.pad_owner[l, iy0:iy1 + 1, ix0:ix1 + 1]
                    sub[mt & (sub == 0)] = oid

    # ---------- rasterisers ----------
    def stamp_claim_line(self, owner, x1, y1, x2, y2, radius, oid):
        """Claim cells for net oid: 0 -> oid, same -> keep, other -> -1 (conflict)."""
        self._claim(owner, x1, y1, x2, y2, radius, oid)

    def stamp_claim_disc(self, owner, x, y, radius, oid):
        self._claim_disc(owner, x, y, radius, oid)

    def _claim_region(self, owner, sel, iy0, iy1, ix0, ix1, oid):
        if not sel.any():
            return
        sub = owner[iy0:iy1 + 1, ix0:ix1 + 1]
        s2 = sub.copy()
        s2[(sel) & (sub == 0)] = oid
        s2[(sel) & (sub != 0) & (sub != oid)] = -1
        sub[:] = s2

    def _claim(self, owner, x1, y1, x2, y2, radius, oid):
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
        self._claim_region(owner, D < r, iy0, iy1, ix0, ix1, oid)

    def _claim_disc(self, owner, x, y, radius, oid):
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
        self._claim_region(owner, np.hypot(X - x, Y - y) < r, iy0, iy1, ix0, ix1, oid)

    def stamp_line(self, arr, x1, y1, x2, y2, radius, val=1):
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
            sub[m] = val

    def stamp_disc(self, arr, x, y, radius, val=1):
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
            sub[m] = val

    # ---------- seeded copper ----------
    def _seed_copper(self):
        c = self.dump.get('copper') or {}
        n = 0
        for ln in c.get('lines') or []:
            l = LAYER_INDEX.get(ln.get('layer'))
            if l is None:
                continue
            w0 = (ln.get('lineWidth') or 10.0) / 2.0
            x1, y1, x2, y2 = ln['startX'], ln['startY'], ln['endX'], ln['endY']
            # a 5 mil track's own track-vs-track rule is 4.02 (rules block)
            self.stamp_line(self.seed_track[l], x1, y1, x2, y2, w0 + NEW_W / 2.0 + CLR_TT)
            self.stamp_line(self.seed_via[l], x1, y1, x2, y2, w0 + NEW_VIA_R + CLR)
            n += 1
        for v in c.get('vias') or []:
            r0 = (v.get('diameter') or 24.0) / 2.0
            for l in range(NL):
                self.stamp_disc(self.seed_track[l], v['x'], v['y'],
                                r0 + NEW_W / 2.0 + CLR)
                self.stamp_disc(self.seed_via[l], v['x'], v['y'],
                                r0 + NEW_VIA_R + CLR)
            n += 1
        self.seed_objects = n

    def _seed_via_owners(self):
        for v in (self.dump.get('copper') or {}).get('vias') or []:
            r0 = (v.get('diameter') or 24.0) / 2.0
            oid = self.net_id.get((v.get('net') or '').strip(), -1)
            for l in range(NL):
                self.stamp_disc(self.via_block[l], v['x'], v['y'],
                                r0 + NEW_W / 2.0 + CLR, oid)

    # ---------- plan storage ----------
    def net_pads(self, net):
        return list(self.nets.get(net, []))

    def commit_segment(self, net, l, x1, y1, x2, y2):
        p = self.plan.setdefault(net, {'width': NEW_W, 'lines': [], 'vias': []})
        p['lines'].append({'Layer': l, 'X1': x1, 'Y1': y1, 'X2': x2, 'Y2': y2})
        oid = self.net_id[net]
        self.stamp_claim_line(self.new_owner_track[l], x1, y1, x2, y2,
                              NEW_W / 2.0 + NEW_W / 2.0 + CLR_TT, oid)
        self.stamp_claim_line(self.new_owner_via[l], x1, y1, x2, y2,
                              NEW_W / 2.0 + NEW_VIA_R + CLR, oid)

    def commit_via(self, net, x, y):
        p = self.plan.setdefault(net, {'width': NEW_W, 'lines': [], 'vias': []})
        p['vias'].append([x, y])
        oid = self.net_id[net]
        for l in range(NL):
            self.stamp_claim_disc(self.new_owner_track[l], x, y,
                                  NEW_VIA_R + NEW_W / 2.0 + CLR, oid)
            self.stamp_claim_disc(self.new_owner_via[l], x, y,
                                  NEW_VIA_R + NEW_VIA_R + CLR, oid)
            self.stamp_claim_disc(self.via_block[l], x, y,
                                  NEW_VIA_R + NEW_W / 2.0 + CLR, oid)

    def drop_net(self, net):
        if self.plan.pop(net, None) is None:
            return
        self.rebuild_new()

    def rebuild_new(self):
        self.new_owner_track[:] = 0
        self.new_owner_via[:] = 0
        self.via_block[:] = 0
        self._seed_via_owners()
        for net, p in self.plan.items():
            oid = self.net_id[net]
            for ln in p['lines']:
                l = ln['Layer']
                self.stamp_claim_line(self.new_owner_track[l], ln['X1'], ln['Y1'],
                                      ln['X2'], ln['Y2'], NEW_W + CLR_TT, oid)
                self.stamp_claim_line(self.new_owner_via[l], ln['X1'], ln['Y1'],
                                      ln['X2'], ln['Y2'],
                                      NEW_W / 2.0 + NEW_VIA_R + CLR, oid)
            for (x, y) in p['vias']:
                for l in range(NL):
                    self.stamp_claim_disc(self.new_owner_track[l], x, y,
                                          NEW_VIA_R + NEW_W / 2.0 + CLR, oid)
                    self.stamp_claim_disc(self.new_owner_via[l], x, y,
                                          NEW_VIA_R * 2 + CLR, oid)

    def prepare_own(self, net):
        """Rasterise only this net's own pad halos (counts, not booleans).

        DRC never flags same-net copper overlap, so a track/via may pass over
        its own pad copper and inside its own halo.  Foreign clearance is then
        exactly (pad_count - own_count) > 0.
        """
        if self.cur == net:
            return
        self.cur = net
        self.own_cnt_t[:] = 0
        self.own_cnt_v[:] = 0
        for p in self.nets.get(net, []):
            for l in p.layers:
                c = self._window(p.x, p.y, max(p.w, p.h) / 2.0 + 18.0)
                if c is None:
                    continue
                ix0, ix1, iy0, iy1, X, Y = c
                D = dist_pad_vec(X, Y, p)
                mt = D < (NEW_W / 2.0 + CLR + DISC)
                mv = D < (NEW_VIA_R + CLR + DISC)
                if mt.any():
                    self.own_cnt_t[l, iy0:iy1 + 1, ix0:ix1 + 1] += mt.astype(np.int16)
                if mv.any():
                    self.own_cnt_v[l, iy0:iy1 + 1, ix0:ix1 + 1] += mv.astype(np.int16)

    def hard_track(self, net):
        """Boolean blocked array for 5 mil tracks of `net` (no new copper).

        Includes pad halos, applied tracks AND applied vias (a 24 mil via blocks
        a 5 mil track within 20.48 mil on every layer)."""
        self.prepare_own(net)
        oid = self.net_id.get(net, 0)
        blk = np.zeros(self.shape, bool)
        for l in range(NL):
            foreign = (self.pad_count[l] - self.own_cnt_t[l]) > 0
            f = foreign | (self.seed_track[l] > 0) | self.edge
            vb = self.via_block[l]
            f |= (vb != 0) & (vb != oid) & (vb > 0)
            blk[l] = f
        return blk

    def hard_via(self, net):
        self.prepare_own(net)
        f = np.zeros((self.ny, self.nx), bool)
        for l in range(NL):
            f |= (self.pad_count_via[l] - self.own_cnt_v[l]) > 0
            f |= (self.seed_via[l] > 0)
        f |= self.edge
        return f

    def owner_track(self):
        return self.new_owner_track

    def owner_via(self):
        return self.new_owner_via
