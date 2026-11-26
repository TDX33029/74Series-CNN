#!/usr/bin/env python3
"""Compute hard-mode pocket size per net -> difficulty order (offline)."""
import json, os, sys, collections
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from model6 import NL, STEP, dist_pad
from router6 import Router6

ROOT = r'D:/Document/tempPrj/74Series-CNN'
BOARD = ROOT + '/tools/routing_batch/applied/B08-3_FC1/_after_cleanup.json'
BRIEF = ROOT + '/tools/routing_batch/deepseek_targets/B08-3_FC1_brief.json'

dump = json.load(open(BOARD, encoding='utf-8'))
targets = list(json.load(open(BRIEF, encoding='utf-8'))['needs_unplanned'])
r = Router6(dump, verbose=False)
out = {}
for net in targets:
    blk, fv = r.hard_masks(net)
    pads = r.net_pads(net)
    # flood from the most constrained pad (fewest hub cells)
    best = None
    for p in pads:
        h = r.pad_hub(net, p)
        if not h:
            best = (0, p)
            break
        if best is None or len(h) < best[0]:
            best = (len(h), p)
    size = 0
    if best and best[0] > 0:
        p = best[1]
        seen = np.zeros((NL, r.ny, r.nx), bool)
        q = collections.deque()
        for (l, ix, iy) in r.pad_hub(net, p):
            seen[l, iy, ix] = True
            q.append((l, ix, iy))
        while q:
            l, x, y = q.popleft()
            b = blk[l]
            for dx, dy in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
                X, Y = x+dx, y+dy
                if 0 <= X < r.nx and 0 <= Y < r.ny and not seen[l,Y,X] and not b[Y,X]:
                    seen[l,Y,X] = True; q.append((l,X,Y))
            if not fv[y,x]:
                for l2 in range(NL):
                    if not seen[l2,y,x] and not blk[l2][y,x]:
                        seen[l2,y,x] = True; q.append((l2,x,y))
        size = int(seen.sum())
    out[net] = size
    print('%-38s pocket=%d' % (net.replace('/B08_S09_FC1/',''), size), flush=True)
json.dump(out, open(ROOT+'/tools/routing_batch/deepseek_b08_3/pockets.json','w'), indent=1)
