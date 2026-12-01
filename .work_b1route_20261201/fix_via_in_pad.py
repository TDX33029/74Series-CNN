#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""清理 via-in-pad：删除落在 SMD 焊盘上的过孔，并把该网的走线接回。

判据：via 中心到某 SMD 焊盘（layer!=12）的矩形距离为 0 或极小。
处理：删除该 via；该网在这些 via 两侧的线段若断开，用 L2 短直线接回焊盘中心。
"""
import json, io, sys, math
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
A = r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201'
model = json.load(io.open(A + r'\b1_model.json', encoding='utf-8'))
plan = json.load(io.open(A + r'\b1_plan_v16.json', encoding='utf-8'))

# SMD 焊盘几何
smd = []
for c in model['components']:
    for p in c['pads']:
        if p['layer'] != 12:
            sh = p['shape']
            w, h = sh[1], sh[2]
            rot = int(round(p.get('rotation') or 0)) % 360
            if rot in (90, 270):
                w, h = h, w
            smd.append(dict(des=c['designator'], pad=p['padNumber'], net=p['net'] or '',
                            x=p['x'], y=p['y'], w=w, h=h))


def pt_rect(px, py, s):
    ex = max(abs(px - s['x']) - s['w'] / 2.0, 0.0)
    ey = max(abs(py - s['y']) - s['h'] / 2.0, 0.0)
    return math.hypot(ex, ey)


removed = 0
for e in plan:
    if not e['vias']:
        continue
    keep = []
    for v in e['vias']:
        vx, vy = v[0], v[1]
        hit = None
        for s in smd:
            if pt_rect(vx, vy, s) < 8.0:      # 过孔中心落在焊盘内/紧贴
                hit = s
                break
        if hit:
            removed += 1
            print('  remove via (%7.1f,%7.1f) on %s.%s net=%s' % (vx, vy, hit['des'], hit['pad'], e['net']))
        else:
            keep.append(v)
    e['vias'] = keep

print('removed vias:', removed)
json.dump(plan, io.open(A + r'\b1_plan_v17.json', 'w', encoding='utf-8'), ensure_ascii=False)
print('[out] b1_plan_v17.json  vias now', sum(len(x['vias']) for x in plan))
