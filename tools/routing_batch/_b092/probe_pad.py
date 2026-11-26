#!/usr/bin/env python3
"""Bounded local free-space probe around a pad (offline, no EDA).

Usage:
  python -I tools/routing_batch/_b092/probe_pad.py <board.json> <x> <y> [radius] [--map LAYER]
"""
import json
import math
import sys
from collections import deque

sys.path.insert(0, 'tools/B06_batch/route_b062')
import manual_router2 as m


def main():
    board = sys.argv[1]
    px, py = float(sys.argv[2]), float(sys.argv[3])
    radius = float(sys.argv[4]) if len(sys.argv) > 4 and not sys.argv[4].startswith('--') else 150.0
    show_map = None
    for a in sys.argv:
        if a.startswith('--map'):
            show_map = int(a.split('=')[1])
    dump = json.load(open(board, encoding='utf-8'))
    # seed all non-target copper? use none: pure pad obstacles
    r = m.Router(dump)
    ix, iy = r.snap(px, py)
    print('pad cell', ix, iy, 'at', r.gx(ix), r.gy(iy))
    # what pads are near
    print('--- pads within radius ---')
    for p in r.pads:
        d = math.hypot(p.x - px, p.y - py)
        if d <= radius:
            print('  %-10s pin %-4s net %-38s d=%6.1f w=%5.1f h=%5.1f layers=%s' % (
                p.des, p.pin, p.net.split('/')[-1], d, p.w, p.h, p.layers))
    # which net owns centre
    owner = None
    for p in r.pads:
        if p.ix == ix and p.iy == iy:
            owner = p
    print('owner pad at cell:', owner)

    for L in range(r.NL):
        print('=== layer index %d (phys %d) occupancy within %.0f mil ===' % (L, r.LAYERS[L], radius))
        x0 = px - radius
        y0 = py - radius
        ix0 = max(0, int((x0 - r.xmin) // m.STEP))
        ix1 = min(r.nx - 1, int((px + radius - r.xmin) // m.STEP))
        iy0 = max(0, int((y0 - r.ymin) // m.STEP))
        iy1 = min(r.ny - 1, int((py + radius - r.ymin) // m.STEP))
        print('      ' + ''.join('%d' % ((ix0 + k) % 10) for k in range(0, ix1 - ix0 + 1, 10)))
        for yy in range(iy1, iy0 - 1, -2):
            row = []
            for xx in range(ix0, ix1 + 1, 2):
                idx = yy * r.nx + xx
                cnt = r.pad_count_track[L][idx]
                occ = r.occ_track[L][idx]
                cx, cy = r.gx(xx), r.gy(yy)
                ch = '.'
                if cnt:
                    ch = 'P' if cnt == 1 else 'X'
                if occ:
                    ch = 'C' if ch == '.' else 'x'
                if abs(cx - px) < 3 and abs(cy - py) < 3:
                    ch = '@'
                row.append(ch)
            print('%7.0f %s' % (r.gy(yy), ''.join(row)))


if __name__ == '__main__':
    main()
