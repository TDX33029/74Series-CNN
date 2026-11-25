#!/usr/bin/env python3
"""Surgical edge fix for /B04_S07_CONV1/C1_B1_0 in the stage-1 plan.

Problem: the plan placed a via at (20, -2023.35), only 20 mil from the TRUE
board edge (x=0). Via copper radius 12.01 mil -> 7.99 mil to the edge, below
the 11.8 mil copper-to-edge rule (this is exactly the B06-4 failure mode).

Fix: J20302 pin 24 is a through-hole pad at (45, -2070), ELLIPSE 1.6 x 63 ->
y -2101.5..-2038.5, so it is available on EVERY copper layer. The via is
therefore unnecessary: run the whole escape on plan layer 3 (EasyEDA 16).

  drop : layer-0 stub (45,-2068.35)->(45,-2048.35)
         layer-0 stub (45,-2048.35)->(20,-2023.35)
         via  (20,-2023.35)
  add  : layer-3 stub (45,-2068.35)->(45,-2023.35)   [inside pad, then out]
  move : layer-3 horizontal (20,-2023.35)->(180,-2023.35)
         becomes            (45,-2023.35)->(180,-2023.35)
"""
import json
import sys

SRC, OUT = sys.argv[1], sys.argv[2]
NET = '/B04_S07_CONV1/C1_B1_0'
Y_RUN = -2023.3465

plan = json.load(open(SRC, encoding='utf-8'))
hit = next((e for e in plan if e['net'] == NET), None)
if hit is None:
    raise SystemExit('net not found: ' + NET)

n_l0, n_v0 = len(hit['lines']), len(hit['vias'])
lines, dropped = [], []
for l in hit['lines']:
    x1, y1, x2, y2 = l['X1'], l['Y1'], l['X2'], l['Y2']
    touches_edge = min(x1, x2) <= 20.0 + 1e-6
    if l['Layer'] == 0 and touches_edge:
        dropped.append(l)
        continue
    if l['Layer'] == 0 and abs(max(y1, y2) - (-2048.3465)) < 1e-6 and abs(min(y1, y2) - (-2068.3465)) < 1e-6:
        dropped.append(l)          # top-layer pad stub, replaced by layer-3 stub
        continue
    lines.append(l)

# re-anchor the layer-3 horizontal escape run at the pad column
for l in lines:
    if (l['Layer'] == 3 and abs(l['Y1'] - Y_RUN) < 1e-6 and abs(l['Y2'] - Y_RUN) < 1e-6
            and min(l['X1'], l['X2']) <= 20.0 + 1e-6):
        l['X1'], l['Y1'], l['X2'], l['Y2'] = 45.0, Y_RUN, max(l['X1'], l['X2']), Y_RUN

# layer-3 stub from inside the pad up to the escape run
lines.insert(0, {'Layer': 3, 'X1': 45.0, 'Y1': -2068.3465, 'X2': 45.0, 'Y2': Y_RUN})

hit['lines'] = lines
hit['vias'] = [v for v in hit['vias'] if not (abs(v[0] - 20.0) < 1e-6 and abs(v[1] - Y_RUN) < 1e-6)]

json.dump(plan, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('net %s: lines %d -> %d, vias %d -> %d' % (NET, n_l0, len(hit['lines']), n_v0, len(hit['vias'])))
print('dropped:'); [print('   ', d) for d in dropped]
print('first 4 lines:')
for l in hit['lines'][:4]:
    print('   L%d %s,%s -> %s,%s' % (l['Layer'], l['X1'], l['Y1'], l['X2'], l['Y2']))
