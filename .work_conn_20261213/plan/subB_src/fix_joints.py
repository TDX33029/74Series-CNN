# -*- coding: utf-8 -*-
"""Remove 90-degree joints between consecutive same-layer segments by inserting
a 0.5 mil 45-degree / axis-aligned chamfer stub (geometry-preserving within 0.35 mil).
usage: python fix_joints.py in.json out.json
"""
import json, sys

D = 0.5
plan = json.load(open(sys.argv[1], encoding='utf-8'))
fixed = 0
skipped = 0

def sgn(v):
    return (v > 0) - (v < 0)

for e in plan:
    if e['failed'] or len(e['lines']) < 2:
        continue
    L = e['lines']
    out = [L[0]]
    for b in L[1:]:
        a = out[-1]
        if (a['Layer'] == b['Layer'] and a['X2'] == b['X1'] and a['Y2'] == b['Y1']):
            ax, ay = a['X2'] - a['X1'], a['Y2'] - a['Y1']
            bx, by = b['X2'] - b['X1'], b['Y2'] - b['Y1']
            ux, uy = sgn(ax), sgn(ay)
            vx, vy = sgn(bx), sgn(by)
            if ux * vx + uy * vy == 0:
                la = (ax * ax + ay * ay) ** 0.5
                lb = (bx * bx + by * by) ** 0.5
                need_a = D * (2 ** 0.5) if (ux and uy) else D
                need_b = D * (2 ** 0.5) if (vx and vy) else D
                if la > need_a * 1.05 and lb > need_b * 1.05:
                    A = (a['X2'] - D * ux, a['Y2'] - D * uy)
                    B = (a['X2'] + D * vx, a['Y2'] + D * vy)
                    a['X2'], a['Y2'] = A
                    out.append({'Layer': a['Layer'], 'X1': A[0], 'Y1': A[1], 'X2': B[0], 'Y2': B[1]})
                    b = {'Layer': b['Layer'], 'X1': B[0], 'Y1': B[1], 'X2': b['X2'], 'Y2': b['Y2']}
                    fixed += 1
                else:
                    skipped += 1
        out.append(b)
    e['lines'] = out

json.dump(plan, open(sys.argv[2], 'w', encoding='utf-8'), ensure_ascii=False)
print('fixed joints:', fixed, 'skipped (too short):', skipped)
