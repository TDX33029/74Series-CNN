"""Efficient independent clearance validator for planned copper.

Two indexes:
  FIXED  - pads + existing copper from the dump (never changes)
  PLAN   - planned segments, added/removed per net
Checks DRC distances using the board's live rules.
"""
import json, math
from collections import defaultdict
from shapely.geometry import LineString, Point, box
from shapely.affinity import rotate as shp_rotate
from shapely.strtree import STRtree

CLR = 5.98          # copper-copper clearance
CLR_TT = 4.02       # track-track clearance
TRK_HW = 5.0
VIA_R = 12.01


def mmnorm(v):
    return v * 1000.0 / 25.4 if abs(v) < 10 else v


def pad_polygon(p):
    sh = p.get('shape') or []
    if len(sh) < 3:
        return None
    w, h = mmnorm(sh[1]), mmnorm(sh[2])
    x, y = p['x'], p['y']
    rot = p.get('rotation') or 0
    kind = sh[0]
    if kind == 'RECT':
        g = box(x - w / 2, y - h / 2, x + w / 2, y + h / 2)
        if rot:
            g = shp_rotate(g, rot, origin=(x, y))
    elif kind == 'OVAL':
        g = Point(x, y).buffer(max(w, h) / 2.0, quad_segs=12)
    else:
        g = Point(x, y).buffer(min(w, h) / 2.0, quad_segs=12)
    return g


class FixedIndex:
    def __init__(self, dump):
        self.pad_geoms = []
        self.pad_net = []
        self.pad_layer = []
        for c in dump['components']:
            for p in c.get('pads', []):
                g = pad_polygon(p)
                if g is None:
                    continue
                self.pad_geoms.append(g)
                self.pad_net.append((p.get('net') or '').strip())
                self.pad_layer.append(p.get('layer'))
        self.pad_tree = STRtree(self.pad_geoms) if self.pad_geoms else None
        self.segs = []
        self.seg_net = []
        self.seg_layer = []
        for ln in (dump.get('copper') or {}).get('lines') or []:
            self.segs.append(LineString([(ln['startX'], ln['startY']), (ln['endX'], ln['endY'])]))
            self.seg_net.append((ln.get('net') or '').strip())
            self.seg_layer.append(ln.get('layer'))
        self.seg_tree = STRtree(self.segs) if self.segs else None
        self.vias = [(v['x'], v['y'], (v.get('net') or '').strip())
                     for v in (dump.get('copper') or {}).get('vias') or []]

    def check(self, net, lines, vias, plan_segs, plan_vias):
        """plan_segs: list of (layer, LineString, net); plan_vias: list of (x, y, net, layer_any)."""
        bad = []
        pcons = [Point(vx, vy) for vx, vy, _ in self.vias]
        for (l, x1, y1, x2, y2) in lines:
            seg = LineString([(x1, y1), (x2, y2)])
            if seg.length <= 1e-9:
                bad.append(('zero-length', '', 0))
                continue
            # --- fixed pads
            q = seg.buffer(TRK_HW + CLR, quad_segs=6)
            for i in self.pad_tree.query(q):
                if self.pad_net[i] == net:
                    continue
                d = seg.distance(self.pad_geoms[i])
                if d < CLR - 0.05:
                    bad.append(('pad', self.pad_net[i], round(d, 3)))
            # --- fixed tracks (same layer only)
            for i in self.seg_tree.query(q):
                if self.seg_layer[i] != l or self.seg_net[i] == net:
                    continue
                d = seg.distance(self.segs[i]) - TRK_HW - TRK_HW
                if d < CLR_TT - 0.05:
                    bad.append(('track', self.seg_net[i], round(d, 3)))
            # --- fixed vias
            for vx, vy, vn in self.vias:
                if vn == net:
                    continue
                if abs(vx - min(x1, x2)) > 60 and abs(vx - max(x1, x2)) > 60:
                    pass
                for px, py in [(x1, y1), (x2, y2)]:
                    pass
                d = seg.distance(Point(vx, vy)) - VIA_R - TRK_HW
                if d < CLR - 0.05:
                    bad.append(('fixedvia', vn, round(d, 3)))
            # --- planned tracks
            for (pl, pseg, pnet) in plan_segs:
                if pnet == net or pl != l:
                    continue
                d = seg.distance(pseg) - TRK_HW - TRK_HW
                if d < CLR_TT - 0.05:
                    bad.append(('plan-track', pnet, round(d, 3)))
            # --- planned vias
            for (px, py, pnet) in plan_vias:
                if pnet == net:
                    continue
                d = seg.distance(Point(px, py)) - VIA_R - TRK_HW
                if d < CLR - 0.05:
                    bad.append(('plan-via', pnet, round(d, 3)))
        for (vx, vy) in vias:
            pt = Point(vx, vy)
            q = pt.buffer(VIA_R + CLR, quad_segs=6)
            for i in self.pad_tree.query(q):
                if self.pad_net[i] == net:
                    continue
                d = pt.distance(self.pad_geoms[i]) - VIA_R
                if d < CLR - 0.05:
                    bad.append(('via-pad', self.pad_net[i], round(d, 3)))
            for i in self.seg_tree.query(q):
                if self.seg_net[i] == net:
                    continue
                d = pt.distance(self.segs[i]) - VIA_R - TRK_HW
                if d < CLR - 0.05:
                    bad.append(('via-track', self.seg_net[i], round(d, 3)))
            for ox, oy, on in self.vias:
                if on == net:
                    continue
                d = math.hypot(vx - ox, vy - oy) - 2 * VIA_R
                if d < CLR - 0.05:
                    bad.append(('via-via', on, round(d, 3)))
            for (px, py, pnet) in plan_vias:
                if pnet == net:
                    continue
                d = math.hypot(vx - px, vy - py) - 2 * VIA_R
                if d < CLR - 0.05:
                    bad.append(('plan-via-via', pnet, round(d, 3)))
            for (pl, pseg, pnet) in plan_segs:
                if pnet == net:
                    continue
                d = pt.distance(pseg) - VIA_R - TRK_HW
                if d < CLR - 0.05:
                    bad.append(('plan-track-via', pnet, round(d, 3)))
        return bad
