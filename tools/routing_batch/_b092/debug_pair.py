#!/usr/bin/env python3
"""Debug a single pad-pair A* solve with mask introspection (offline)."""
import json
import math
import sys

sys.path.insert(0, 'tools/B06_batch/route_b062')
import manual_router2 as m
from collections import Counter


def main():
    board, net, a_des, a_pin, b_des, b_pin = sys.argv[1:7]
    max_states = int(sys.argv[7]) if len(sys.argv) > 7 else 3000000
    dump = json.load(open(board, encoding='utf-8'))
    r = m.Router(dump)
    pads = [p for p in r.nets[net] if p.net == net]
    a = [p for p in pads if p.des == a_des and p.pin == a_pin][0]
    b = [p for p in pads if p.des == b_des and p.pin == b_pin][0]
    print('A', a.des, a.pin, a.x, a.y, 'cell', a.ix, a.iy, 'layers', a.layers, 'w/h', a.w, a.h, a.kind)
    print('B', b.des, b.pin, b.x, b.y, 'cell', b.ix, b.iy, 'layers', b.layers, 'w/h', b.w, b.h, b.kind)
    own_t, own_v = r.own_sets(net)
    for tag, p in (('A', a), ('B', b)):
        l = p.layers[0]
        idx = p.iy * r.nx + p.ix
        print(' %s layer %d: pad_count=%d own=%s occ=%d' % (tag, l, r.pad_count_track[l][idx], idx in own_t[l], r.occ_track[l][idx]))
        # neighbourhood stats
        cnts = Counter()
        free = 0
        for dx in range(-2, 3):
            for dy in range(-2, 3):
                nidx = (p.iy + dy) * r.nx + (p.ix + dx)
                cnts[int(r.pad_count_track[l][nidx])] += 1
                if r.pad_count_track[l][nidx] == 0 and r.occ_track[l][nidx] == 0:
                    free += 1
        print('   5x5 pad_count hist', dict(cnts), 'free cells', free)
    # who else claims cells at A's centre on each layer
    for l in range(r.NL):
        idx = a.iy * r.nx + a.ix
        c = r.pad_count_track[l][idx]
        if c:
            owners = sorted({(p.des, p.pin, p.net) for p in r.pads if p.ix == a.ix and p.iy == a.iy and l in p.layers})
            print('   layer %d cnt=%d owners=%s' % (l, c, owners))
    pts, why = r.route_pair(net, a, b, max_states=max_states)
    print('route_pair =>', why, 'points', None if pts is None else len(pts))


if __name__ == '__main__':
    main()
