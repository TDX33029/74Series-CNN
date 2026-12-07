# -*- coding: utf-8 -*-
"""离线验证 power_vias 的第二阶段（焊盘-焊盘连接），不碰 EDA。

usage: test_links.py <board> [round]
读 .work_route_20261205/power/<board>/dump_clean_<r>.json 与 drc_before_<r>.json。
"""
import json
import os
import sys

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
sys.path.insert(0, os.path.join(ROOT, '.work_b04r_route_20261202/scripts'))

import power_vias as P  # noqa: E402


def main():
    b = sys.argv[1]
    rnd = int(sys.argv[2]) if len(sys.argv) > 2 else 0
    d = os.path.join(P.OUTDIR, b)
    dc = os.path.join(d, 'dump_clean_%d.json' % rnd)
    drc = os.path.join(d, 'drc_before_%d.json' % rnd)
    targets = P.parse_drc(drc)
    print('targets', len(targets), targets[:4])
    plan, done, miss, dropped = P.plan_bfs(dc, targets, radius_mil=520)
    print('bfs: done %d miss %d dropped %d' % (len(done), len(miss), len(dropped)))
    lp, ld, lm = P.plan_links(dc, miss, set(s for (_n, s, _v) in done), radius_mil=520)
    print('links: done %d miss %d' % (len(ld), len(lm)))
    for x in ld[:8]:
        print('   ', x[1], x[2])
    print('剩余无位:', len(lm), lm[:10])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
