"""Definitive reachability: replicate manual_router2 A* graph exactly, flood-fill it.

For each target net report:
  - which pads are in the start component
  - whether all pads share one component
  - component size
"""
import json, sys, time, math
from collections import deque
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
STEP = m.STEP
xmin, ymin, xmax, ymax = r.xmin, r.ymin, r.xmax, r.ymax
DIRS = m.DIRS

# pre-extract as python lists for speed
padc = [[int(v) for v in r.pad_count_track[l]] for l in range(NL)]
track = [[int(v) for v in r.occ_track[l]] for l in range(NL)]
padv = [[int(v) for v in r.pad_count_via[l]] for l in range(NL)]
occv = [[int(v) for v in r.occ_via[l]] for l in range(NL)]

def flood(net, max_states=8_000_000):
    val = r.net_val[net]
    own_t, own_v = r.own_sets(net)
    ownl = [own_t[l] for l in range(NL)]
    # blocked arrays as python bytearrays
    blk = []
    for l in range(NL):
        b = bytearray(nx * ny)
        pc = padc[l]
        tr = track[l]
        ot = ownl[l]
        for idx in range(nx * ny):
            if pc[idx]:
                if not (idx in ot and pc[idx] == 1):
                    b[idx] = 1
                    continue
            v = tr[idx]
            if v != 0 and v != val:
                b[idx] = 1
        blk.append(b)
    # via allowed
    vok = bytearray(nx * ny)
    for idx in range(nx * ny):
        ok = 1
        for l in range(NL):
            if padv[l][idx]:
                ok = 0; break
            v = occv[l][idx]
            if v != 0 and v != val:
                ok = 0; break
        vok[idx] = ok
    pads = [p for p in r.nets[net] if p.net == net]
    sp = pads[0]
    common = [l for l in sp.layers if l in pads[1].layers] if len(pads) > 1 else sp.layers
    start = (sp.ix, sp.iy, (common or sp.layers)[0])
    goals = {}
    for pi, p in enumerate(pads[1:], 1):
        for l in p.layers:
            goals.setdefault((p.ix, p.iy, l), pi)
    seenT = bytearray(NL * nx * ny)
    q = deque()
    si = start[2] * nx * ny + start[1] * nx + start[0]
    seenT[si] = 1
    q.append(start)
    hit = set()
    states = 0
    ex = xmin + m.EDGE_TRACK
    while q:
        ix, iy, l = q.popleft()
        states += 1
        if states > max_states:
            return None, states, 'budget'
        g = goals.get((ix, iy, l))
        if g is not None:
            hit.add(g)
        x = xmin + ix * STEP
        y = ymin + iy * STEP
        inside = not (x < ex or x > xmax - m.EDGE_TRACK or y < ymin + m.EDGE_TRACK or y > ymax - m.EDGE_TRACK)
        base = l * nx * ny
        if inside:
            b = blk[l]
            for dx, dy, _s in DIRS:
                X = ix + dx
                Y = iy + dy
                if X < 0 or Y < 0 or X >= nx or Y >= ny:
                    continue
                nidx = Y * nx + X
                k = base + nidx
                if seenT[k]:
                    continue
                if b[nidx]:
                    continue
                seenT[k] = 1
                q.append((X, Y, l))
        idx0 = iy * nx + ix
        if vok[idx0]:
            for l2 in range(NL):
                if l2 == l:
                    continue
                k = l2 * nx * ny + idx0
                if seenT[k]:
                    continue
                seenT[k] = 1
                q.append((ix, iy, l2))
    return (hit, states, 'done')

rows = []
t_all = time.time()
for i, net in enumerate(targets):
    t0 = time.time()
    pads = [p for p in r.nets[net] if p.net == net]
    hit, states, why = flood(net)
    if hit is None:
        verdict = 'BUDGET'
        allok = False
    else:
        allok = len(pads) > 1 and len(hit) == len(pads) - 1
        verdict = 'CONNECTED' if allok else 'SEALED(%d/%d)' % (len(hit), len(pads) - 1)
    rows.append((net, verdict, states, len(pads), round(time.time() - t0, 1)))
    print('[%2d/%d] %-32s %-14s states=%d pads=%d %.1fs' % (
        i + 1, len(targets), net, verdict, states, len(pads), time.time() - t0), flush=True)

conn = [x for x in rows if x[1] == 'CONNECTED']
sealed = [x for x in rows if x[1] != 'CONNECTED']
print('\n=== CONNECTED %d / %d  (%.1f min)' % (len(conn), len(rows), (time.time() - t_all) / 60))
print('SEALED/BUDGET:', ','.join(x[0] for x in sealed))
json.dump([{'net': n, 'verdict': v, 'states': s, 'pads': p, 'sec': t} for n, v, s, p, t in rows],
          open('scratch_b093_plan/reach_final.json', 'w', encoding='utf-8'), indent=1)
