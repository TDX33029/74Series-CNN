import json, sys, time, math
import numpy as np
sys.path.insert(0, 'tools/B06_batch/route_b062')
sys.path.insert(0, 'tools/routing_batch')
import manual_router2 as m
from route_targeted import build_seed

board = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
dump = json.load(open(board, encoding='utf-8'))
targets = json.load(open('tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json', encoding='utf-8'))['needs_unplanned']
r = m.Router(dump)
r.seed_plan(build_seed(dump, set(targets)))
nx, ny, NL = r.nx, r.ny, r.NL

net = sys.argv[1]
x0, x1 = float(sys.argv[2]), float(sys.argv[3])
y0, y1 = float(sys.argv[4]), float(sys.argv[5])
layer = int(sys.argv[6]) if len(sys.argv) > 6 else 1

pads = [p for p in r.nets[net] if p.net == net]
val = r.net_val[net]
own_t, own_v = r.own_sets(net)

ix0 = r.snap(x0, y0)[0]; ix1 = r.snap(x1, y1)[0]
iy0 = r.snap(x0, y0)[1]; iy1 = r.snap(x1, y1)[1]
ix0, ix1 = min(ix0, ix1), max(ix0, ix1)
iy0, iy1 = min(iy0, iy1), max(iy0, iy1)
print('window ix', ix0, ix1, 'iy', iy0, iy1, 'layer', layer)

for p in pads:
    print('pad', p.des, p.pin, 'ix', p.ix, 'iy', p.iy, 'w,h', round(p.w,1), round(p.h,1), 'kind', p.kind, 'layers', p.layers)

# print map, 2 cells per char
rows = []
for iy in range(iy1, iy0 - 1, -2):
    row = []
    for ix in range(ix0, ix1 + 1):
        idx = iy * nx + ix
        ch = '.'
        if r.occ_track[layer][idx] != 0:
            ch = 'C' if r.occ_track[layer][idx] == val else '#'
        if r.pad_count_track[layer][idx]:
            ch = 'p'
        if idx in own_t[layer]:
            ch = 'o'
        # pads of this net
        for p in pads:
            if abs(p.ix - ix) <= 1 and abs(p.iy - iy) <= 1:
                ch = 'S' if p is pads[0] else 'G'
        row.append(ch)
    rows.append(''.join(row))
print('\n'.join(rows))
