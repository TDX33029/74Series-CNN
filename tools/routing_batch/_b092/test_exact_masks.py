#!/usr/bin/env python3
"""Test: does removing manual_router2's +2 / +2.5 mil mask padding unseal pads?

Subclass Router with exact margins (pad 11.0, copper 16.0/23.0) and report
whether a pad can escape and whether a pair solves.
Pure offline.
"""
import json
import math
import sys

import numpy as np

sys.path.insert(0, 'tools/B06_batch/route_b062')
import manual_router2 as m


class Router2(m.Router):
    def _build_pad_masks(self):
        self.pad_mask_track = [np.zeros((self.ny, self.nx), np.uint8) for _ in range(self.NL)]
        self.pad_mask_via = [np.zeros((self.ny, self.nx), np.uint8) for _ in range(self.NL)]
        self.pad_count_track = [np.zeros((self.ny, self.nx), np.uint8) for _ in range(self.NL)]
        self.pad_count_via = [np.zeros((self.ny, self.nx), np.uint8) for _ in range(self.NL)]
        for p in self.pads:
            for l in p.layers:
                c = self._pad_cells(p, m.PAD_MARGIN)
                if c:
                    ix0, ix1, iy0, iy1, D = c
                    mask = D < m.PAD_MARGIN          # exact 11.0
                    self.pad_mask_track[l][iy0:iy1 + 1, ix0:ix1 + 1] |= mask.astype(np.uint8)
                    self.pad_count_track[l][iy0:iy1 + 1, ix0:ix1 + 1] += mask.astype(np.uint8)
                c = self._pad_cells(p, m.VIA_PAD_MARGIN)
                if c:
                    ix0, ix1, iy0, iy1, D = c
                    mask = D < m.VIA_PAD_MARGIN      # exact 18.0
                    self.pad_mask_via[l][iy0:iy1 + 1, ix0:ix1 + 1] |= mask.astype(np.uint8)
                    self.pad_count_via[l][iy0:iy1 + 1, ix0:ix1 + 1] += mask.astype(np.uint8)
        self.pad_mask_track = [a.ravel() for a in self.pad_mask_track]
        self.pad_mask_via = [a.ravel() for a in self.pad_mask_via]
        self.pad_count_track = [a.ravel() for a in self.pad_count_track]
        self.pad_count_via = [a.ravel() for a in self.pad_count_via]

    def stamp_seg(self, arrs, x1, y1, x2, y2, radius, val):
        r = radius                                # exact, no +2.5
        ix0 = max(0, int(math.floor((min(x1, x2) - r - self.xmin) / m.STEP)))
        ix1 = min(self.nx - 1, int(math.ceil((max(x1, x2) + r - self.xmin) / m.STEP)))
        iy0 = max(0, int(math.floor((min(y1, y2) - r - self.ymin) / m.STEP)))
        iy1 = min(self.ny - 1, int(math.ceil((max(y1, y2) + r - self.ymin) / m.STEP)))
        if ix1 < ix0 or iy1 < iy0:
            return
        xs = self.xmin + np.arange(ix0, ix1 + 1) * m.STEP
        ys = self.ymin + np.arange(iy0, iy1 + 1) * m.STEP
        X, Y = np.meshgrid(xs, ys)
        dx, dy = x2 - x1, y2 - y1
        l2 = dx * dx + dy * dy
        if l2 <= 1e-9:
            D = np.hypot(X - x1, Y - y1)
        else:
            t = np.clip(((X - x1) * dx + (Y - y1) * dy) / l2, 0.0, 1.0)
            D = np.hypot(X - (x1 + t * dx), Y - (y1 + t * dy))
        mask = D < r
        for arr in arrs:
            arr = arr.reshape(self.ny, self.nx)
            sub = arr[iy0:iy1 + 1, ix0:ix1 + 1]
            sub[mask & ((sub == 0) | (sub == val))] = val

    def stamp_disc(self, arrs, x, y, radius, val):
        r = radius
        ix0 = max(0, int(math.floor((x - r - self.xmin) / m.STEP)))
        ix1 = min(self.nx - 1, int(math.ceil((x + r - self.xmin) / m.STEP)))
        iy0 = max(0, int(math.floor((y - r - self.ymin) / m.STEP)))
        iy1 = min(self.ny - 1, int(math.ceil((y + r - self.ymin) / m.STEP)))
        xs = self.xmin + np.arange(ix0, ix1 + 1) * m.STEP
        ys = self.ymin + np.arange(iy0, iy1 + 1) * m.STEP
        X, Y = np.meshgrid(xs, ys)
        D = np.hypot(X - x, Y - y)
        mask = D < r
        for arr in arrs:
            arr = arr.reshape(self.ny, self.nx)
            sub = arr[iy0:iy1 + 1, ix0:ix1 + 1]
            sub[mask & ((sub == 0) | (sub == val))] = val


def main():
    board, needs, net, a_des, a_pin, b_des, b_pin = sys.argv[1:8]
    max_states = int(sys.argv[8]) if len(sys.argv) > 8 else 3000000
    sys.path.insert(0, 'tools/routing_batch')
    import route_targeted as rt
    dump = json.load(open(board, encoding='utf-8'))
    targets = [n for n in json.load(open(needs, encoding='utf-8')) if n]
    seed = rt.build_seed(dump, set(targets))
    r = Router2(dump)
    print('seeded', r.seed_plan(seed), 'protected', len(r.protected))
    pads = [p for p in r.nets[net] if p.net == net]
    a = [p for p in pads if p.des == a_des and p.pin == a_pin][0]
    b = [p for p in pads if p.des == b_des and p.pin == b_pin][0]
    own_t, own_v = r.own_sets(net)
    for tag, p in (('A', a), ('B', b)):
        for l in p.layers:
            idx = p.iy * r.nx + p.ix
            print('%s l=%d cnt=%d own=%s occ=%d via_cnt=%d' % (
                tag, l, r.pad_count_track[l][idx], idx in own_t[l], r.occ_track[l][idx], r.pad_count_via[l][idx]))
    pts, why = r.route_pair(net, a, b, max_states=max_states)
    print('route_pair =>', why, 'pts', None if pts is None else len(pts))
    if pts:
        lines, vias = r.path_to_plan(pts)
        print('lines', len(lines), 'vias', len(vias))
        for ln in lines[:10]:
            print('  ', ln)


if __name__ == '__main__':
    main()
