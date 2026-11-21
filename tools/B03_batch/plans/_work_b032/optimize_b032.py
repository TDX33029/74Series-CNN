#!/usr/bin/env python3
"""B03-2_MEMORY offline layout optimizer (no EDA access).

Hard constraints replicate strict_check.py exactly:
  - same-layer different-net pad gap >= 6 mil (point-to-point, r=max(pad w,h)/2)
  - pad inside board with EDGE margin (J exempt)
  - same-layer body overlap area <= 4 mil^2
Extra user requirement: adjacent bodies in same column gap 8~12 mil (never 0).

Objective: pin-alignment (weight 5) > wire-span (weight 0.05) > connection-left bias.
"""
import json, math, re, random, copy, sys, collections

BOARD = 'tools/B03_batch/data/B03-2_MEMORY_board.json'
OUT = 'tools/B03_batch/plans/B03-2_MEMORY/layout.json'
CLEAR, EDGE, EDGE_SAFE = 6.0, 11.8, 15.0
SKIP = {'GND', 'VCC', '+5V', '+VLED', 'VLED', '+3V3'}
def norm(n): return (n or '').upper()

b = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in b['comps']}
poly = next(o['polygon'] for o in b['outline'] if o.get('polygon') and o['polygon'][0] == 'R')
X0, YTOP, BW, BH = map(float, poly[1:5])
X1, Y0, Y1 = X0 + BW, YTOP - BH, YTOP

def fpLW(fp):
    m = re.search(r'L([\d.]+)-W([\d.]+)', fp or '')
    return (float(m.group(1)) * 1000 / 25.4, float(m.group(2)) * 1000 / 25.4) if m else (None, None)

def pr(p):
    pa = p.get('pad') or []
    return max(pa[1], pa[2]) / 2 if len(pa) >= 3 else 31.5

U = [c for c in b['comps'] if c['des'].startswith('U')]
L, BHX, BHY, PTOP, PBOT = {}, {}, {}, {}, {}
RPADS = {}
for c in U:
    d = c['des']
    l, w = fpLW(c['fp'])
    L[d] = l
    rot = abs(c.get('rot', 0)) % 180
    BHX[d], BHY[d] = (w / 2, l / 2) if rot == 90 else (l / 2, w / 2)
    RPADS[d] = [(p['x'] - c['x'], p['y'] - c['y'], pr(p), p.get('net') or '') for p in c['pins']]
    PTOP[d] = max(oy + r for _, oy, r, _ in RPADS[d])
    PBOT[d] = max(-oy + r for _, oy, r, _ in RPADS[d])

# J network ideal y and per-chip connection count (replicates pin_deviation.py)
j = next(c for c in b['comps'] if c['des'].startswith('J'))
net_y = collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:
        net_y[p['net']].append(float(p['y']))
net_y = {n: sum(v) / len(v) for n, v in net_y.items()}
ideal, npin = {}, {}
for c in U:
    ns = set(p['net'] for p in c['pins'] if p['net'] in net_y)
    ideal[c['des']] = sum(net_y[n] for n in ns) / len(ns) if ns else None
    npin[c['des']] = len(ns)

# fixed-object absolute pads (never moved)
FIXED = []
for c in b['comps']:
    if c['des'].startswith('U'):
        continue
    for p in c['pins']:
        FIXED.append((float(p['x']), float(p['y']), pr(p), p.get('net') or '', c['des'], c.get('layer')))

COLX = [570.0, 1265.0, 1960.0, 2655.0, 2710.0, 3200.0]
GAP = 10.0

def place_column(seq, gap):
    """seq sorted by ideal descending; returns y per chip with optimal column top."""
    if not seq:
        return {}
    seq = sorted(seq, key=lambda d: -(ideal[d] if ideal[d] is not None else -1e9))
    offs = [0.0]
    for i in range(1, len(seq)):
        offs.append(offs[-1] + (L[seq[i - 1]] + L[seq[i]]) / 2 + gap)
    vals = sorted((ideal[d] if ideal[d] is not None else -2000) + offs[i] for i, d in enumerate(seq))
    ytop = vals[len(vals) // 2]
    BODY_EDGE = 5.0
    lo = max(Y0 + EDGE_SAFE + PBOT[seq[-1]], Y0 + BODY_EDGE + BHY[seq[-1]]) + offs[-1]
    hi = min(Y1 - EDGE_SAFE - PTOP[seq[0]], Y1 - BODY_EDGE - BHY[seq[0]])
    if lo <= hi:
        ytop = min(max(ytop, lo), hi)
    return {d: ytop - offs[i] for i, d in enumerate(seq)}

def make_pos(assign_cols, gap=GAP):
    pos = {}
    for x in COLX:
        pos.update({d: (x, y) for d, y in place_column(assign_cols[x], gap).items()})
    return pos

def all_pads(pos):
    pads = list(FIXED)
    for d, (x, y) in pos.items():
        for ox, oy, r, net in RPADS[d]:
            pads.append((x + ox, y + oy, r, net, d, 1))
    return pads

def check(pos):
    pads = all_pads(pos)
    fail = 0; min_gap = 1e9; worst = None
    n = len(pads)
    for i in range(n):
        x1, y1, r1, net1, d1, l1 = pads[i]
        for k in range(i + 1, n):
            x2, y2, r2, net2, d2, l2 = pads[k]
            if d1 == d2 or l1 != l2:
                continue
            if net1 and net2 and net1 == net2:
                continue
            g = math.hypot(x1 - x2, y1 - y2) - r1 - r2
            if g < min_gap:
                min_gap, worst = g, (d1, d2)
            if g < CLEAR:
                fail += 1
    # board edge (only U; fixed already pass at baseline)
    for x, y, r, net, d, lay in pads:
        if not d.startswith('U'):
            continue
        if x - r < X0 + EDGE or x + r > X1 - EDGE or y - r < Y0 + EDGE or y + r > Y1 - EDGE:
            fail += 1
    # body overlap (same layer)
    ds = sorted(pos)
    for i in range(len(ds)):
        a = ds[i]; xa, ya = pos[a]
        for k in range(i + 1, len(ds)):
            c = ds[k]; xc, yc = pos[c]
            ox = min(xa + BHX[a], xc + BHX[c]) - max(xa - BHX[a], xc - BHX[c])
            oy = min(ya + BHY[a], yc + BHY[c]) - max(ya - BHY[a], yc - BHY[c])
            if ox > 0 and oy > 0 and ox * oy > 4:
                fail += 1
    return fail, min_gap, worst

def pin_dev(pos):
    return sum(abs(pos[d][1] - ideal[d]) for d in pos if ideal[d] is not None)

def wire_span(pos):
    nets = collections.defaultdict(list)
    for c in b['comps']:
        d = c['des']
        bx, by = pos[d] if d in pos else (c['x'], c['y'])
        for p in c['pins']:
            if p['net'] and norm(p['net']) not in SKIP:
                nets[p['net']].append((bx + (p['x'] - c['x']), by + (p['y'] - c['y'])))
    total = 0.0
    for pts in nets.values():
        if len(pts) < 2:
            continue
        xs = [q[0] for q in pts]; ys = [q[1] for q in pts]
        total += (max(xs) - min(xs)) + (max(ys) - min(ys))
    return total

def cost(pos):
    return pin_dev(pos) * 5.0 + wire_span(pos) * 0.05 + sum(npin[d] * pos[d][0] for d in pos) * 0.5

def summary(pos):
    gaps = []
    for x in COLX:
        seq = sorted([d for d in col_of if col_of[d] == x], key=lambda d: -pos[d][1])
        for i in range(len(seq) - 1):
            up, dn = seq[i], seq[i + 1]
            g = pos[up][1] - pos[dn][1] - (L[up] + L[dn]) / 2
            gaps.append((up, dn, g))
    return gaps

# baseline verification
base_pos = {c['des']: (c['x'], c['y']) for c in U}
print('BASELINE pin_dev=%.0f wire=%.0f check=%s' % (pin_dev(base_pos), wire_span(base_pos), check(base_pos)[0]))

# seed assignment (hand-constructed near-optimum)
seed = {x: [] for x in COLX}
for d, x in [('U4009', 570), ('U4010', 570), ('U4011', 1265), ('U4014', 1265),
             ('U4016', 1960), ('U4017', 1960), ('U4018', 2655),
             ('U4049', 2710), ('U4031', 3200)]:
    seed[float(x)].append(d)

random.seed(20261121)
cur = copy.deepcopy(seed)
cur_pos = make_pos(cur)
cur_cost = cost(cur_pos)
fail, mg, wt = check(cur_pos)
print('SEED pin_dev=%.0f wire=%.0f cost=%.0f check=%d mingap=%.2f %s' %
      (pin_dev(cur_pos), wire_span(cur_pos), cur_cost, fail, mg, wt))
if fail:
    print('SEED INVALID'); sys.exit(2)
best, best_pos, best_cost = copy.deepcopy(cur), cur_pos, cur_cost

ITERS = 6000
T0, T1 = 4000.0, 1.0
acc = 0
for it in range(ITERS):
    T = T0 * (T1 / T0) ** (it / ITERS)
    new = copy.deepcopy(cur)
    op = random.random()
    chips = list(RPADS)
    if op < 0.45:
        a, z = random.sample(chips, 2)
        for x in COLX:
            if a in new[x]: new[x].remove(a)
            if z in new[x]: new[x].remove(z)
        # find original columns
        cola = next(x for x in COLX if a in cur[x])
        colz = next(x for x in COLX if z in cur[x])
        new[cola].append(z); new[colz].append(a)
    elif op < 0.8:
        a = random.choice(chips)
        cola = next(x for x in COLX if a in cur[x])
        to = random.choice([x for x in COLX if x != cola and len(new[x]) < 2])
        new[cola].remove(a); new[to].append(a)
    else:
        # swap gap variant via slight per-column y shift is not needed; try 3-chip->reject
        a = random.choice(chips)
        cola = next(x for x in COLX if a in cur[x])
        to = random.choice([x for x in COLX if x != cola])
        if len(new[to]) >= 2:
            continue
        new[cola].remove(a); new[to].append(a)
    if any(len(new[x]) > 2 for x in COLX):
        continue
    np_ = make_pos(new)
    f, mg, wt = check(np_)
    if f:
        continue
    nc = cost(np_)
    if nc < cur_cost or random.random() < math.exp((cur_cost - nc) / T):
        cur, cur_cost, cur_pos = new, nc, np_
        acc += 1
        if nc < best_cost:
            best, best_pos, best_cost = copy.deepcopy(new), np_, nc

col_of = {d: x for x in COLX for d in best[x]}
print('BEST pin_dev=%.0f wire=%.0f cost=%.0f accepted=%d' %
      (pin_dev(best_pos), wire_span(best_pos), best_cost, acc))
f, mg, wt = check(best_pos)
print('BEST check=%d minpadgap=%.2f %s' % (f, mg, wt))
for x in COLX:
    seq = sorted(best[x], key=lambda d: -best_pos[d][1])
    print('  col x=%4.0f : %s' % (x, ' '.join('%s@%.1f' % (d, best_pos[d][1]) for d in seq)))
print('  adjacent body gaps:')
for up, dn, g in summary(best_pos):
    print('    %s-%s gap=%.2f' % (up, dn, g))

out = {}
for d in sorted(RPADS):
    x, y = best_pos[d]
    out[d] = {'x': round(x, 2), 'y': round(y, 2), 'rot': comps[d]['rot'], 'layer': comps[d]['layer']}
json.dump(out, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('wrote', OUT)
