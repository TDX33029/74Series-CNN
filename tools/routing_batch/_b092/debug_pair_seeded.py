#!/usr/bin/env python3
"""Debug a pad pair WITH the route_targeted seeding policy (offline)."""
import json
import sys

sys.path.insert(0, 'tools/B06_batch/route_b062')
sys.path.insert(0, 'tools/routing_batch')
import manual_router2 as m
import route_targeted as rt


def main():
    board, needs, net, a_des, a_pin, b_des, b_pin = sys.argv[1:8]
    max_states = int(sys.argv[8]) if len(sys.argv) > 8 else 3000000
    dump = json.load(open(board, encoding='utf-8'))
    targets = [n for n in json.load(open(needs, encoding='utf-8')) if n]
    seed = rt.build_seed(dump, set(targets))
    r = m.Router(dump)
    n = r.seed_plan(seed)
    print('seeded %d obj, protected %d nets' % (n, len(r.protected)))
    pads = [p for p in r.nets[net] if p.net == net]
    a = [p for p in pads if p.des == a_des and p.pin == a_pin][0]
    b = [p for p in pads if p.des == b_des and p.pin == b_pin][0]
    own_t, own_v = r.own_sets(net)
    for tag, p in (('A', a), ('B', b)):
        print('%s %s.%s cell(%d,%d) layers=%s' % (tag, p.des, p.pin, p.ix, p.iy, p.layers))
        for l in p.layers:
            idx = p.iy * r.nx + p.ix
            print('   l=%d cnt=%d own=%s occ=%d via_cnt=%d' % (
                l, r.pad_count_track[l][idx], idx in own_t[l], r.occ_track[l][idx], r.pad_count_via[l][idx]))
    # walk the 8 neighbours of A on each of its layers
    for l in a.layers:
        for di, (dx, dy, st) in enumerate(m.DIRS):
            nxi, nyi = a.ix + dx, a.iy + dy
            idx = nyi * r.nx + nxi
            print('   A l=%d dir%d -> cnt=%d own=%s occ=%d val_ok=%s' % (
                l, di, r.pad_count_track[l][idx], idx in own_t[l], r.occ_track[l][idx],
                r.occ_track[l][idx] == r.net_val[net]))
    pts, why = r.route_pair(net, a, b, max_states=max_states)
    print('route_pair =>', why, 'points', None if pts is None else len(pts))


if __name__ == '__main__':
    main()
