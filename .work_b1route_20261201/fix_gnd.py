#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为 4 个未连通的 GND SMD 焊盘补 L2 短走线（H/V/45°，避让已布铜）。

配对（都在底层、距离近）：
  Q68.2 (3190.5,1806.2) <-> R142.1 (3252.6,1753.0)   d=81.8
  Q64.2 (3190.5, 986.2) <-> R144.1 (3252.6,1083.0)   d=115.0
"""
import json, io, sys, math
import numpy as np
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201')
import router2 as RR

A = r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201'
MODEL = A + r'\b1_model.json'
PLAN = A + r'\b1_plan_v8.json'
OUT = A + r'\b1_plan_v9.json'

PAIRS = [
    ((3190.5, 1806.2), (3252.6, 1753.0), 'Q68.2->R142.1'),
    ((3190.5, 986.2), (3252.6, 1083.0), 'Q64.2->R144.1'),
]

b = RR.Board(MODEL)
pad_infl, th_own, body = RR.build_static(b, False)
R = RR.Router(b, pad_infl, th_own, body)
nid = b.net_id['GND']

# 载入既有计划占用
plan = json.load(io.open(PLAN, encoding='utf-8'))
for e in plan:
    if e.get('failed'):
        continue
    eid = b.net_id.get(e['net'])
    if eid is None:
        continue
    for l in e['lines']:
        li = RR.LIDX.get(l['Layer'])
        if li is None:
            continue
        RR.stamp_seg(R.trk, li, l['X1'], l['Y1'], l['X2'], l['Y2'], RR.TRK_INFL, True)
        bb = RR._bbox_cells(min(l['X1'], l['X2']) - RR.TRK_INFL, max(l['X1'], l['X2']) + RR.TRK_INFL,
                            min(l['Y1'], l['Y2']) - RR.TRK_INFL, max(l['Y1'], l['Y2']) + RR.TRK_INFL)
        if bb:
            ix0, ix1, iy0, iy1 = bb
            dd = RR.seg_dist_grid(l['X1'], l['Y1'], l['X2'], l['Y2'], ix0, ix1, iy0, iy1)
            R.trk_net[li, iy0:iy1 + 1, ix0:ix1 + 1][dd <= RR.TRK_INFL] = eid
    for v in e['vias']:
        i_, j_ = int(round(v[1] / RR.STEP)), int(round(v[0] / RR.STEP))
        R.via_use[i_, j_] = True
        R.via_net[i_, j_] = eid
        R.stamp_via_block(eid, i_, j_)
print('[load] plan occupied', flush=True)

ok = R.ok_mask(nid)
added = []
for (s, g, label) in PAIRS:
    path = R.astar(nid, s, g, ok, start_layers=[RR.LIDX[2]], goal_layers=[RR.LIDX[2]],
                   margin_extra=260.0, max_expand=900000)
    if path is None:
        print('  FAIL', label)
        continue
    segs, vias = RR.simplify(path, ok, R.th_own, nid)
    # 只允许 L2
    segs = [x for x in segs if x[0] == RR.LIDX[2]]
    print('  OK  %-16s segs=%d vias=%d' % (label, len(segs), len(vias)))
    for (li, x1, y1, x2, y2) in segs:
        added.append(dict(Layer=RR.LAYERS[li], X1=round(x1, 3), Y1=round(y1, 3),
                          X2=round(x2, 3), Y2=round(y2, 3)))
        RR.stamp_seg(R.trk, li, x1, y1, x2, y2, RR.TRK_INFL, True)
        bb = RR._bbox_cells(min(x1, x2) - RR.TRK_INFL, max(x1, x2) + RR.TRK_INFL,
                            min(y1, y2) - RR.TRK_INFL, max(y1, y2) + RR.TRK_INFL)
        if bb:
            ix0, ix1, iy0, iy1 = bb
            dd = RR.seg_dist_grid(x1, y1, x2, y2, ix0, ix1, iy0, iy1)
            R.trk_net[li, iy0:iy1 + 1, ix0:ix1 + 1][dd <= RR.TRK_INFL] = nid
    ok = R.ok_mask(nid)

# 合并进计划
for e in plan:
    if e['net'] == 'GND':
        e['lines'] = e['lines'] + added
        print('[merge] GND now has', len(e['lines']), 'lines')
        break
else:
    plan.append(dict(net='GND', width=RR.TRACK_W, lines=added, vias=[], failed=False))
    print('[merge] created GND entry with', len(added), 'lines')

json.dump(plan, io.open(OUT, 'w', encoding='utf-8'), ensure_ascii=False)
print('[out]', OUT, 'total lines', sum(len(x['lines']) for x in plan))
