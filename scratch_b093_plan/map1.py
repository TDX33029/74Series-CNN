import json, sys, math
import numpy as np
sys.path.insert(0, 'tools/B06_batch/route_b062')
sys.path.insert(0, 'tools/routing_batch')
import manual_router2 as m
from route_targeted import build_seed

BOARD = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
dump = json.load(open(BOARD, encoding='utf-8'))
brief = json.load(open('tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json', encoding='utf-8'))
targets = brief['needs_unplanned']
r = m.Router(dump)
r.seed_plan(build_seed(dump, set(targets)))
nx, ny, NL = r.nx, r.ny, r.NL
val2net = {v: k for k, v in r.net_val.items()}

net = sys.argv[1]
xa, xb = float(sys.argv[2]), float(sys.argv[3])
ya, yb = float(sys.argv[4]), float(sys.argv[5])
layer = int(sys.argv[6])

pads = [p for p in r.nets[net] if p.net == net]
val = r.net_val[net]
own_t, own_v = r.own_sets(net)
ix0, iy0 = r.snap(xa, ya); ix1, iy1 = r.snap(xb, yb)
ix0, ix1 = sorted((ix0, ix1)); iy0, iy1 = sorted((iy0, iy1))
print('net', net, 'pads', [(p.des, p.ix, p.iy) for p in pads])
print('window ix[%d..%d] iy[%d..%d] layer %d ; cell size %s' % (ix0, ix1, iy0, iy1, layer, m.STEP))
hdr = '     ' + ''.join(str((ix0+i)//100 % 10) for i in range(ix1-ix0+1))
print(hdr)
for iy in range(iy1, iy0-1, -1):
    row = []
    for ix in range(ix0, ix1+1):
        idx = iy*nx+ix
        cnt = r.pad_count_track[layer][idx]
        o = r.occ_track[layer][idx]
        ch = '.'
        if o != 0:
            ch = 'c' if o == val else 'C'
        if cnt:
            ch = 'o' if idx in own_t[layer] else 'p'
        for k, p in enumerate(pads):
            if p.ix == ix and p.iy == iy:
                ch = 'S' if k == 0 else ('G' if k == 1 else str(k))
        row.append(ch)
    print('%5d' % iy + ''.join(row))
