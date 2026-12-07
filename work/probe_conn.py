# -*- coding: utf-8 -*-
"""连通性诊断：空板网格里 start 能否到达 goal（逐层 + 过孔换层）。

usage: probe_conn.py <model> <net>
"""
import json
import os
import sys
from collections import deque

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, ROOT + '/.work_b04r_route_20261202/scripts')
import router_v18 as R
import numpy as np

model = R.Model(sys.argv[1])
net = sys.argv[2]
m = R.build_masks(model)
nid = model.net_id[net]
ok, vok = R.build_ok(m, nid)
print('STEP', R.STEP, 'NX,NY,NL', R.NX, R.NY, R.NL)
print('ok free per layer:', [int(ok[li].sum()) for li in range(R.NL)])
print('vok free cells:', int(vok.sum()))
pins = model.nets[net]
a, b = pins[0], pins[1]
starts = []
if a['layer'] == 12:
    starts = [(li, int(round(a['x'] / R.STEP)), int(round(a['y'] / R.STEP)))
              for li in range(R.NL)]
else:
    li = R.LIDX[a['layer']]
    starts = [(li, int(round(a['x'] / R.STEP)), int(round(a['y'] / R.STEP)))]
gix = int(round(b['x'] / R.STEP)); giy = int(round(b['y'] / R.STEP))
gl = set(range(R.NL)) if b['layer'] == 12 else {R.LIDX[b['layer']]}
print('starts', [(li, bool(ok[li, y, x])) for li, x, y in starts], 'goal', (b['x'], b['y']), gl)
seen = np.zeros((R.NL, R.NY, R.NX), dtype=bool)
q = deque()
for li, x, y in starts:
    if ok[li, y, x]:
        seen[li, y, x] = True
        q.append((li, x, y))
cnt = 0
hit = False
while q:
    li, x, y = q.popleft()
    cnt += 1
    if x == gix and y == giy and li in gl:
        hit = True
        print('REACHED after', cnt, 'cells')
        break
    if vok[y, x]:
        for l2 in range(R.NL):
            if l2 != li and ok[l2, y, x] and not seen[l2, y, x]:
                seen[l2, y, x] = True
                q.append((l2, x, y))
    for (dx, dy), _c in zip(R.DIRS, R.DCOST):
        nx, ny = x + dx, y + dy
        if 0 <= nx < R.NX and 0 <= ny < R.NY and ok[li, ny, nx] and not seen[li, ny, nx]:
            seen[li, ny, nx] = True
            q.append((li, nx, ny))
print('visited', cnt, 'of free', int(ok.sum()), 'hit=', hit)
for li in range(R.NL):
    print('  layer %d seen %d / free %d' % (R.LAYERS[li], int(seen[li].sum()), int(ok[li].sum())))
