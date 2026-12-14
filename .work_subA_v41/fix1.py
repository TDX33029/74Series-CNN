#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Re-route one net so that its own vias keep >=26 mil centre distance (hole-hole >= 23.81)."""
import json, math, sys, subprocess
sys.path.insert(0, '.work_subA_v41')
import astar

NET = sys.argv[1] if len(sys.argv) > 1 else 'DATA2'
PLAN = '.work_conn_20261213/plan/subA_v41_plan.json'
POWER = {'GND', '+5V', '+VLED'}

pads = astar.load_pads()
M = astar.Maps(pads)
S = json.load(open('.work_conn_20261213/plan/signal_nets_new.json', encoding='utf-8'))
V = json.load(open('.work_conn_20261213/plan/plan_final_v28.json', encoding='utf-8'))
state = json.load(open('.work_subA_v41/state.json', encoding='utf-8'))
byk = {(p['ds'], str(p['pin'])): p for p in pads}
def net_pads(net):
    return [byk[(e['conn'], str(int(e['pin'])))] for e in S[net]]

# rebuild maps with every routed net except NET
for n, st in state.items():
    if n == NET:
        continue
    if st['status'] == 'ok':
        M.commit(st['lines'], st['vias'])

ps = net_pads(NET)
R = astar.infl(26.0)

def block_vias(vb, pts):
    vb = bytearray(vb)
    NX, NY = astar.NX, astar.NY
    for (px, py) in pts:
        i0 = max(astar.KI0, int(math.floor((px - R) / astar.G)))
        i1 = min(astar.KI1, int(math.ceil((px + R) / astar.G)))
        j0 = max(astar.KJ0, int(math.floor((py - R) / astar.G)))
        j1 = min(astar.KJ1, int(math.ceil((py + R) / astar.G)))
        for j in range(j0, j1 + 1):
            for i in range(i0, i1 + 1):
                if (i * astar.G - px) ** 2 + (j * astar.G - py) ** 2 < R * R:
                    vb[(j - astar.KJ0) * NX + (i - astar.KI0)] = 1
    return bytes(vb)

extra = []
best = None
for rnd in range(8):
    tb, vb = M.for_net(ps)
    vb2 = block_vias(vb, extra)
    res = None
    for vc in (90.0, 40.0, 160.0):
        r = astar.prim(tb, vb2, ps, vc, 3000000) if hasattr(astar, 'prim') else None
        if r is None:
            # inline prim (astar module has no prim; runner does)
            from runner import prim as primf
            r = primf(tb, vb2, ps, vc, 3000000)
        if r:
            res = r
            break
    if not res:
        print('round %d: FAIL' % rnd)
        break
    lines, vias = res
    bad = []
    for i in range(len(vias)):
        for j in range(i + 1, len(vias)):
            d = math.hypot(vias[i][0] - vias[j][0], vias[i][1] - vias[j][1])
            if d < 23.81:
                bad.append((vias[i], vias[j], round(d, 2)))
    print('round %d: segs=%d vias=%d bad-pairs=%d' % (rnd, len(lines), len(vias), len(bad)), bad)
    if not bad:
        best = (lines, vias)
        break
    for (a, b, d) in bad:
        for p in (a, b):
            if p not in extra:
                extra.append(p)

if not best:
    print('NO FIX')
    sys.exit(1)
lines, vias = best
plan = json.load(open(PLAN, encoding='utf-8'))
for e in plan:
    if e['net'] == NET:
        e['lines'] = lines
        e['vias'] = vias
json.dump(plan, open('.work_subA_v41/_cand2.json', 'w'), ensure_ascii=False)
r1 = subprocess.run([sys.executable, '.work_conn_20261213/plan/check21.py', '.work_subA_v41/_cand2.json'], capture_output=True, text=True)
r2 = subprocess.run([sys.executable, '.work_conn_20261213/plan/angle_check.py', '.work_subA_v41/_cand2.json'], capture_output=True, text=True)
print(r1.stdout, r2.stdout)
ok = 'total: 0' in r1.stdout and 'non-HV45: 0' in r2.stdout and '90deg joints: 0' in r2.stdout
print('legal', ok)
if ok:
    json.dump(plan, open(PLAN, 'w'), ensure_ascii=False)
    st = state[NET]
    st['lines'] = lines
    st['vias'] = vias
    json.dump(state, open('.work_subA_v41/state.json', 'w'), ensure_ascii=False)
    print('written')
