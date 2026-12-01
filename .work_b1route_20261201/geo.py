#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""精确几何净空检查器（真实 DRC 规则 + 空间分桶）。

规则取自 b1_dump.json 的 rules.spacingMil：
  track-track 4.02 / track-pad 5.98 / track-hole 6.93 / track-outline 11.8
  via-pad 5.98 / via-via 5.98 / via-track 5.98 / via-outline 11.8
线宽 6.0，过孔外径 24.02。
"""
import math, collections

R_TRK_TRK = 4.02
R_TRK_PAD = 5.98
R_TRK_HOLE = 6.93
R_TRK_EDGE = 11.8
R_VIA_PAD = 5.98
R_VIA_VIA = 5.98
R_VIA_TRK = 5.98
R_VIA_EDGE = 11.8
TRACK_W = 6.0
VIA_R = 24.02 / 2.0

MARGIN = 0.3          # 额外安全余量（mil）

import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from verify_plan import pt_pad_dist, pt_seg_dist, seg_seg_dist, seg_pad_dist


def _bucket(v):
    return int(math.floor(v / 100.0))


class Checker:
    def __init__(self, model, outline_pad=11.8):
        self.pads = []
        for c in model['components']:
            for p in c['pads']:
                self.pads.append(dict(des=c['designator'], pad=p['padNumber'],
                                      net=p['net'] or '', x=p['x'], y=p['y'],
                                      layer=p['layer'], shape=p['shape'],
                                      rotation=p.get('rotation') or 0,
                                      hole=p.get('hole')))
        pts = model['outline']['points']
        xs = [q[0] for q in pts]
        ys = [q[1] for q in pts]
        self.x0, self.x1 = min(xs), max(xs)
        self.y0, self.y1 = min(ys), max(ys)
        self.tracks = []        # (net, layer, x1,y1,x2,y2)
        self.vias = []          # (net, x, y)
        self._index()

    # ---------- 索引 ----------
    def _index(self):
        self.pad_b = collections.defaultdict(list)
        for i, p in enumerate(self.pads):
            n = max(p['shape'][1], p['shape'][2]) / 2.0 + 40.0
            for bx in range(_bucket(p['x'] - n), _bucket(p['x'] + n) + 1):
                for by in range(_bucket(p['y'] - n), _bucket(p['y'] + n) + 1):
                    self.pad_b[(bx, by)].append(i)
        self.trk_b = collections.defaultdict(list)
        for i, t in enumerate(self.tracks):
            self.trk_b[(t[1], _bucket(min(t[2], t[4])), _bucket(min(t[3], t[5])))]  # placeholder
        self.trk_b = collections.defaultdict(list)
        for i, t in enumerate(self.tracks):
            self._add_trk_idx(i, t)
        self.via_b = collections.defaultdict(list)
        for i, v in enumerate(self.vias):
            self.via_b[(_bucket(v[1]), _bucket(v[2]))].append(i)

    def _add_trk_idx(self, i, t):
        net, ly, x1, y1, x2, y2 = t
        for bx in range(_bucket(min(x1, x2) - 20), _bucket(max(x1, x2) + 20) + 1):
            for by in range(_bucket(min(y1, y2) - 20), _bucket(max(y1, y2) + 20) + 1):
                self.trk_b[(ly, bx, by)].append(i)

    def add_track(self, net, ly, x1, y1, x2, y2):
        self.tracks.append((net, ly, x1, y1, x2, y2))
        self._add_trk_idx(len(self.tracks) - 1, (net, ly, x1, y1, x2, y2))

    def add_via(self, net, x, y):
        self.vias.append((net, x, y))
        self.via_b[(_bucket(x), _bucket(y))].append(len(self.vias) - 1)

    def clear_tracks(self):
        self.tracks = []
        self.vias = []
        self.trk_b = collections.defaultdict(list)
        self.via_b = collections.defaultdict(list)

    def rebuild(self, tracks, vias):
        self.clear_tracks()
        for t in tracks:
            self.add_track(*t)
        for v in vias:
            self.add_via(*v)

    # ---------- 判定 ----------
    def _cand_pads(self, x1, y1, x2, y2, grow=60.0):
        seen = set()
        for bx in range(_bucket(min(x1, x2) - grow), _bucket(max(x1, x2) + grow) + 1):
            for by in range(_bucket(min(y1, y2) - grow), _bucket(max(y1, y2) + grow) + 1):
                for i in self.pad_b.get((bx, by), ()):
                    if i not in seen:
                        seen.add(i)
                        yield self.pads[i]

    def _cand_trks(self, ly, x1, y1, x2, y2):
        seen = set()
        for bx in range(_bucket(min(x1, x2) - 40), _bucket(max(x1, x2) + 40) + 1):
            for by in range(_bucket(min(y1, y2) - 40), _bucket(max(y1, y2) + 40) + 1):
                for i in self.trk_b.get((ly, bx, by), ()):
                    if i not in seen:
                        seen.add(i)
                        yield self.tracks[i]

    def _cand_vias(self, x1, y1, x2, y2):
        seen = set()
        for bx in range(_bucket(min(x1, x2) - 40), _bucket(max(x1, x2) + 40) + 1):
            for by in range(_bucket(min(y1, y2) - 40), _bucket(max(y1, y2) + 40) + 1):
                for i in self.via_b.get((bx, by), ()):
                    if i not in seen:
                        seen.add(i)
                        yield self.vias[i]

    def seg_clear(self, net, ly, x1, y1, x2, y2, verbose=False):
        """线段是否满足全部净空（对异网）。"""
        # 板边
        if (min(x1, x2) < self.x0 + R_TRK_EDGE + TRACK_W / 2.0 - 1e-9 or
                max(x1, x2) > self.x1 - R_TRK_EDGE - TRACK_W / 2.0 + 1e-9 or
                min(y1, y2) < self.y0 + R_TRK_EDGE + TRACK_W / 2.0 - 1e-9 or
                max(y1, y2) > self.y1 - R_TRK_EDGE - TRACK_W / 2.0 + 1e-9):
            if verbose:
                print('      edge violation')
            return False
        # 焊盘
        for p in self._cand_pads(x1, y1, x2, y2):
            pl = p['layer']
            if pl == 12:
                on = True
            elif pl == 2:
                on = (ly == 2)
            elif pl == 1:
                on = (ly == 1)
            else:
                on = False
            if not on or p['net'] == net:
                continue
            d = seg_pad_dist(x1, y1, x2, y2, p) - TRACK_W / 2.0
            if d < R_TRK_PAD + MARGIN:
                if verbose:
                    print('      pad %s.%s d=%.3f' % (p['des'], p['pad'], d))
                return False
        # 孔
        for p in self._cand_pads(x1, y1, x2, y2):
            if not p['hole'] or p['net'] == net:
                continue
            hr = p['hole'][1] / 2.0
            d = pt_seg_dist(p['x'], p['y'], x1, y1, x2, y2) - hr - TRACK_W / 2.0
            if d < R_TRK_HOLE + MARGIN:
                if verbose:
                    print('      hole %s.%s d=%.3f' % (p['des'], p['pad'], d))
                return False
        # 走线
        for t in self._cand_trks(ly, x1, y1, x2, y2):
            tn, _, ax1, ay1, ax2, ay2 = t
            if tn == net:
                continue
            d = seg_seg_dist((x1, y1, x2, y2), (ax1, ay1, ax2, ay2)) - TRACK_W
            if d < R_TRK_TRK + MARGIN:
                if verbose:
                    print('      track %s d=%.3f' % (tn, d))
                return False
        # 过孔
        for (vn, vx, vy) in self._cand_vias(x1, y1, x2, y2):
            if vn == net:
                continue
            d = pt_seg_dist(vx, vy, x1, y1, x2, y2) - VIA_R - TRACK_W / 2.0
            if d < R_VIA_TRK + MARGIN:
                if verbose:
                    print('      via %s d=%.3f' % (vn, d))
                return False
        return True

    def seg_pad_touch(self, net, ly, x1, y1, x2, y2):
        """线段端点/本体是否压在本网焊盘上（用于连通性判定，不做净空）。"""
        for p in self._cand_pads(x1, y1, x2, y2):
            if p['net'] != net:
                continue
            pl = p['layer']
            on = (pl == 12) or (pl == 2 and ly == 2) or (pl == 1 and ly == 1)
            if not on:
                continue
            if seg_pad_dist(x1, y1, x2, y2, p) <= 0.5:
                return True
        return False
