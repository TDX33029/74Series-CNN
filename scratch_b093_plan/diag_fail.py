import json, sys, time
from collections import Counter
import numpy as np
sys.path.insert(0, 'scratch_b093_plan')
import ds_router

BOARD = 'tools/routing_batch/applied/B09-3_FC2/_after_cleanup_fix.json'
dump = json.load(open(BOARD, encoding='utf-8'))
brief = json.load(open('tools/routing_batch/deepseek_targets/B09-3_FC2_brief.json', encoding='utf-8'))
targets = brief['needs_unplanned']
b = ds_router.Board(dump, step=5.0)
print('grid %dx%d' % (b.nx, b.ny))

orig_padT = b.padT.copy()
orig_occT = b.occT.copy()

# net /B09_S09_FC2/FC_A_LAT4 fails
for net in sys.argv[1].split(','):
    r = ds_router.NetRouter(b, net)
    pads = b.by_net[net]
    print('==', net, 'pads', [(p.des, p.pin, round(p.x,1), round(p.y,1), p.layers) for p in pads])
    free = r.free_np
    for p in pads:
        cells = r.own_cells(p)
        print('   pad %s.%s own free cells: %d' % (p.des, p.pin, len(cells)))
    # connected component sizes per layer around each pad
    from scipy import ndimage
    lab = [ndimage.label(free[l], structure=np.ones((3, 3), int)) for l in range(ds_router.NL)]
    for p in pads:
        for l in p.layers:
            lb = lab[l][0][p.iy, p.ix]
            sz = (lab[l][0] == lb).sum() if lb else 0
            print('   pad %-10s.%-3s layer %d label=%d size=%d' % (p.des, p.pin, l, lb, sz))
