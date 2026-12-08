#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""诊断「某个电源焊盘为什么打不了孔」：把 via_bad 的每一条阻塞原因打出来。

usage: python work/why_blocked.py B05A_POOL1_b4 R5071_1 [--r N]
"""
import json
import os
import sys

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
import exact_clr as E  # noqa: E402


def main():
    board = sys.argv[1]
    suf = sys.argv[2]
    rd = 0
    if '--r' in sys.argv:
        rd = int(sys.argv[sys.argv.index('--r') + 1])
    p = os.path.join('.work_route_20261205/finish', board, 'dump_%d.json' % rd)
    dump = json.load(open(p, encoding='utf-8'))
    d = E.build(dump)
    pad = None
    for c in dump.get('components') or []:
        for q in c.get('pads') or []:
            nm = q.get('number') or q.get('name') or ''
            tag = '%s_%s' % (c.get('designator'), nm)
            if tag == suf or (q.get('suffix') == suf):
                pad = q
                break
        if pad:
            break
    if not pad:
        print('找不到焊盘', suf)
        for c in dump.get('components') or []:
            for q in c.get('pads') or []:
                print(' sample', c.get('designator'), q.get('number'), q.get('x'), q.get('y'),
                      q.get('width'), q.get('height'), q.get('layer'))
            break
        return 2
    x, y = float(pad['x']), float(pad['y'])
    w, h = float(pad.get('width') or 0), float(pad.get('height') or 0)
    lay = int(pad.get('layer') or 0)
    net = pad.get('net') or ''
    print('%s: net=%s layer=%s x=%.2f y=%.2f w=%.2f h=%.2f shape=%s holes=%s'
          % (suf, net, lay, x, y, w, h, pad.get('shape'), pad.get('hole')))
    print('room=%.2f' % E.room(d, net, lay, x, y))
    bad = E.via_bad(d, net, x, y, extra=0.2)
    print('孔在焊盘中心: %d 条阻塞' % len(bad))
    for k, n, dist, l2 in bad[:12]:
        print('   %-6s %-28s 余 %.2f  L%s' % (k, n, dist, l2))
    # 焊盘四周 40/70 mil 处各试一次，看哪一侧还有空间
    for dx, dy, tag in ((0, 40, '上'), (0, -40, '下'), (40, 0, '右'), (-40, 0, '左')):
        b = E.via_bad(d, net, x + dx, y + dy, extra=0.2)
        print('偏移 %-2s (%+.0f,%+.0f): %d 阻塞  room=%.1f'
              % (tag, dx, dy, len(b), E.room(d, net, lay, x + dx, y + dy)))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
