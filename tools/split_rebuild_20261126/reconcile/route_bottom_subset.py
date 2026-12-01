#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-1：对剩余 22 个信号网做纯底层 A*（不使用过孔），逐网写入。"""
import json, math, sys, urllib.request
import numpy as np
from pathlib import Path
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parent))
from b1_grid_route import (STEP, NX, NY, pad_allow_indices, astar, simplify,
                           mst_edges, raster_line, raster_pad, BOARD_W, BOARD_H)

ROOT = Path(r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126')
DUMP = ROOT / '.work/auth/b1_dump_after_lines.json'
SNAP = ROOT / '.work/auth/b1_lines_snapshot.json'
OUT = ROOT / '.work/auth/b1_bottom_plan.json'
URL = 'http://127.0.0.1:49620/execute'
LAYER = 2
PAD_INFLATE = 11.0
TRACK_INFLATE = 14.0
TARGET = {'C1_ACC17','C1_ACC18','C1_ACC19','C1_ACC20','C1_ACC21','C1_ACC22','C1_ACC23','C1_ACC24','C1_ACC31','C1_RQ_HIGH','C1_RQ_HIGH_L0_0','C1_RQ_HIGH_L0_1','C1_RQ_HIGH_L0_2','C1_RQ_HIGH_L0_3','C1_RQ_NEG_N','C1_SAT_FLAG','C1_ACC29','C1_ACC30','C1_BM16','C1_PSUM_C3','C1_S34_C2','C1_SUM27'}

d = json.loads(DUMP.read_text(encoding='utf-8'))
snap = json.loads(SNAP.read_text(encoding='utf-8'))
pads_by_net = defaultdict(list)
allpads = []
for c in d['components']:
    for p in c['pads']:
        p = dict(p); p['ref'] = c['designator']; p['pad'] = p.get('padNumber')
        allpads.append(p)
        if p.get('net'):
            pads_by_net[p['net'].split('/')[-1]].append(p)

pad_block = {LAYER: np.zeros((NY, NX), dtype=bool)}
track_block = {LAYER: np.zeros((NY, NX), dtype=bool)}
for p in allpads:
    if p.get('layer') in (2, 12):
        raster_pad(pad_block, p, [LAYER], PAD_INFLATE)
pad_block[LAYER][0:3, :] = True; pad_block[LAYER][-3:, :] = True
pad_block[LAYER][:, 0:3] = True; pad_block[LAYER][:, -3:] = True
for l in snap:
    if l['layer'] == LAYER:
        raster_line(track_block, LAYER, l['sx'], l['sy'], l['ex'], l['ey'], TRACK_INFLATE)

plan = []
for net in sorted(TARGET):
    pins = pads_by_net.get(net, [])
    if len(pins) < 2:
        print('SKIP pins', net); continue
    edges = mst_edges(pins)
    idx = {id(p): i for i, p in enumerate(pins)}
    # 本网焊盘全部可踩
    allow = set()
    for p in pins:
        allow |= pad_allow_indices(p, PAD_INFLATE)
    lines = []
    ok = True
    last = None
    for A, B in edges:
        sa = (int(round(A['x'] / STEP)), int(round(A['y'] / STEP)))
        sb = (int(round(B['x'] / STEP)), int(round(B['y'] / STEP)))
        path = astar(LAYER, sa, sb, pad_block, track_block, allow)
        if not path:
            last = (A['ref'], A['pad'], B['ref'], B['pad'])
            ok = False; break
        path = simplify(path, LAYER, lambda ix, iy: bool(pad_block[LAYER][iy, ix] or track_block[LAYER][iy, ix]), allow)
        pts = [(A['x'], A['y'])] + [(ix * STEP, iy * STEP) for ix, iy in path] + [(B['x'], B['y'])]
        clean = [pts[0]]
        for q in pts[1:]:
            if math.hypot(q[0] - clean[-1][0], q[1] - clean[-1][1]) < 1e-6:
                continue
            clean.append(q)
        for k in range(len(clean) - 1):
            x1, y1 = clean[k]; x2, y2 = clean[k + 1]
            if math.hypot(x1 - x2, y1 - y2) < 1e-6:
                continue
            lines.append({'net': net, 'layer': LAYER, 'x1': round(x1, 3), 'y1': round(y1, 3),
                          'x2': round(x2, 3), 'y2': round(y2, 3)})
    if not ok:
        print('FAIL', net, last)
        continue
    # 把本网路线加入障碍，避免后面的网压线
    for s in lines:
        raster_line(track_block, LAYER, s['x1'], s['y1'], s['x2'], s['y2'], TRACK_INFLATE)
    plan.append({'net': net, 'lines': lines})
    print('OK', net, 'lines', len(lines))

json.dump(plan, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('planned nets', len(plan), 'lines', sum(len(x['lines']) for x in plan))

# 写入板子
def post(code):
    req = urllib.request.Request(URL, data=json.dumps({'code': code}).encode('utf-8'),
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=240) as r:
        return json.loads(r.read().decode('utf-8'))

lines = []
for e in plan:
    for s in e['lines']:
        lines.append({'net': e['net'], 'layer': s['layer'], 'x1': s['x1'], 'y1': s['y1'], 'x2': s['x2'], 'y2': s['y2']})
created = 0
for i in range(0, len(lines), 40):
    code = ("const items=%s;let ok=0,err=0;for(const it of items){try{const o=await eda.pcb_PrimitiveLine.create(it.net,it.layer,it.x1,it.y1,it.x2,it.y2,6);if(o)ok++;else err++;}catch(e){err++;}}return JSON.stringify({ok:ok,err:err});") % json.dumps(lines[i:i+40])
    r = json.loads(post(code)['result'])
    created += r.get('ok', 0)
    print('chunk', i, r)
print('created', created)
print(post("const s=await eda.pcb_Document.save();return JSON.stringify({save:s});"))
