"""Driver: route 78 residual nets with multiple orderings + rip-up rounds.

Key design points
  * geometry is validated independently with shapely after every round
    (track->foreign pad, track->foreign track, via->foreign copper);
  * nets that fail are retried after ripping up only nets that geometrically
    block them (the targets themselves), never the 138 applied nets;
  * applied copper and power nets are permanently protected.
"""
import json, sys, time, math, random
from collections import Counter, defaultdict
import numpy as np
sys.path.insert(0, 'scratch_b093_plan')
import ds_router
from shapely.geometry import LineString, Point, box
from shapely.strtree import STRtree

BOARD = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
BRIEF = 'tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json'


def load():
    dump = json.load(open(BOARD, encoding='utf-8'))
    brief = json.load(open(BRIEF, encoding='utf-8'))
    return dump, brief


def build_pad_geoms(dump, net):
    """Shapely polygons for all pads NOT belonging to `net`."""
    geoms = []
    for c in dump['components']:
        for p in c.get('pads', []):
            n = (p.get('net') or '').strip()
            if not n or n == net:
                continue
            sh = p.get('shape') or []
            if len(sh) < 3:
                continue
            w = ds_router.mmnorm(sh[1])
            h = ds_router.mmnorm(sh[2])
            x, y = p['x'], p['y']
            rot = p.get('rotation') or 0
            kind = sh[0]
            if kind == 'RECT':
                from shapely.affinity import rotate as rrot
                g = box(x - w / 2, y - h / 2, x + w / 2, y + h / 2)
                if rot:
                    g = rrot(g, rot, origin=(x, y))
            elif kind == 'OVAL':
                g = Point(x, y).buffer(max(w, h) / 2.0, quad_segs=16)
            else:
                g = Point(x, y).buffer(min(w, h) / 2.0, quad_segs=16)
            geoms.append((n, g))
    return geoms


class Validator:
    """Independent DRC-style checker for one net's planned copper."""

    def __init__(self, dump):
        self.dump = dump
        # all existing copper, grouped by net
        self.track = defaultdict(list)   # net -> [(layer, LineString)]
        self.vias = defaultdict(list)    # net -> [(x, y)]
        for ln in (dump.get('copper') or {}).get('lines') or []:
            n = (ln.get('net') or '').strip()
            lay = ln.get('layer')
            if not n or lay is None:
                continue
            self.track[n].append((lay, LineString([(ln['startX'], ln['startY']),
                                                   (ln['endX'], ln['endY'])])))
        for v in (dump.get('copper') or {}).get('vias') or []:
            n = (v.get('net') or '').strip()
            if n:
                self.vias[n].append((v['x'], v['y']))
        self.pad_cache = {}

    def pads_excluding(self, net):
        if net not in self.pad_cache:
            self.pad_cache[net] = build_pad_geoms(self.dump, net)
        return self.pad_cache[net]

    def check_net(self, net, lines, vias, apply_net=None):
        """Return list of (kind, detail, distance) violations for this net."""
        bad = []
        padg = self.pads_excluding(net)
        # index pads by bbox for speed
        tree = STRtree([g for _, g in padg])
        own_track = self.track.get(net, [])
        own_vias = self.vias.get(net, [])
        # include other newly planned nets? caller passes cumulative state via register()
        for (l, x1, y1, x2, y2) in lines:
            seg = LineString([(x1, y1), (x2, y2)])
            if seg.length == 0:
                continue
            buf = seg.buffer(5.0 + 5.98, quad_segs=8)   # track half + clearance
            for i in tree.query(buf):
                n, g = padg[i]
                d = seg.distance(g)
                if d < 5.98 + 0.001:
                    bad.append(('pad', n, round(d, 3)))
            # tracks of other nets on same layer
            for onet, segs in self.track.items():
                if onet == net:
                    continue
                for (ol, oseg) in segs:
                    if ol != l:
                        continue
                    d = seg.distance(oseg)
                    if d < 4.02 + 0.001:
                        bad.append(('track', onet, round(d, 3)))
            # vias of other nets (any layer)
            for onet, vs in self.vias.items():
                if onet == net:
                    continue
                for (vx, vy) in vs:
                    d = seg.distance(Point(vx, vy)) - 12.01
                    if d < 4.02 - 0.001:
                        bad.append(('via-track', onet, round(d, 3)))
        for (vx, vy) in vias:
            pt = Point(vx, vy)
            vbuf = pt.buffer(12.01 + 5.98, quad_segs=8)
            for i in tree.query(vbuf):
                n, g = padg[i]
                d = pt.distance(g) - 12.01
                if d < 5.98 - 0.001:
                    bad.append(('via-pad', n, round(d, 3)))
            for onet, segs in self.track.items():
                if onet == net:
                    continue
                for (ol, oseg) in segs:
                    d = pt.distance(oseg) - 12.01
                    if d < 4.02 - 0.001:
                        bad.append(('via-track', onet, round(d, 3)))
            for onet, vs in self.vias.items():
                if onet == net:
                    continue
                for (ox, oy) in vs:
                    d = math.hypot(vx - ox, vy - oy) - 24.02
                    if d < 5.98 - 0.001:
                        bad.append(('via-via', onet, round(d, 3)))
        return bad

    def register(self, net, lines, vias):
        for (l, x1, y1, x2, y2) in lines:
            self.track[net].append((l, LineString([(x1, y1), (x2, y2)])))
        for (vx, vy) in vias:
            self.vias[net].append((vx, vy))

    def unregister(self, net):
        self.track.pop(net, None)
        self.vias.pop(net, None)
