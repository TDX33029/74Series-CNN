import json, itertools, sys
from geom import GEO, BOARD_H, EDGE, GAP_ROW, col_span, col_avail, feasible

TYPES = {
    '20A': ['U5005', 'U5006', 'U5007'],
    '20B': ['U5016', 'U5029'],
    '20C': ['U5039'],
    '16A': ['U5001', 'U5002', 'U5003', 'U5004'],
    '16B': ['U5018', 'U5019', 'U5022', 'U5023'],
    '14A': ['U5008', 'U5009', 'U5033', 'U5034', 'U5035', 'U5036', 'U5037', 'U5038', 'U5040', 'U5041', 'U5043', 'U5045'],
    '14B': ['U5030'],
    '14C': ['U5031', 'U5032', 'U5042', 'U5044'],
}
TKEYS = list(TYPES)
CNT = {k: len(v) for k, v in TYPES.items()}

def comp_feasible(combo):
    des = []
    for t, n in combo.items():
        des += TYPES[t][:n]
    # order: longest first (top->bottom optimal for span? span depends on ends)
    best = None
    for perm in set(itertools.permutations(des)):
        if not feasible(list(perm)):
            continue
        sp = col_span(list(perm))
        if best is None or sp < best[0]:
            best = (sp, perm)
    return best

# enumerate all multisets of <=4 chips (max 4 per column) and test feasibility
combos = []
for k in range(1, 5):
    for c in itertools.combinations_with_replacement(TKEYS, k):
        combo = {}
        for t in c:
            combo[t] = combo.get(t, 0) + 1
        if any(combo[t] > CNT[t] for t in combo):
            continue
        r = comp_feasible(combo)
        if r:
            combo['_span'] = round(r[0], 1)
            combos.append(combo)

print('feasible column multisets:', len(combos))
# DFS to cover all chips with exactly N columns, minimise width
best_sol = []

def width_of(combo):
    ws = [max(GEO[TYPES[t][0]]['W'] for t in combo if t != '_span') for _ in [0]]
    return ws[0]

def col_params(combo):
    ts = [t for t in combo if t != '_span']
    W = max(GEO[TYPES[t][0]]['W'] for t in ts)
    hh = max(GEO[TYPES[t][0]]['hh'] for t in ts)
    return W, hh

def dfs(idx, remaining, cols, ncols_max):
    global best_sol
    if sum(remaining.values()) == 0:
        if len(cols) <= ncols_max:
            # width with margin 15 per gap
            total = 0
            prev = None
            for c in cols:
                W, hh = col_params(c)
                if prev is not None:
                    total += 2 * prev[0] + hh + prev[1] + 6 + 15
                prev = (W, hh)
            total += 2 * prev[0]
            best_sol.append((total, list(cols)))
        return
    if len(cols) >= ncols_max:
        return
    for ci in range(idx, len(combos)):
        c = combos[ci]
        if all(remaining.get(t, 0) >= c.get(t, 0) for t in c if t != '_span'):
            rem = dict(remaining)
            for t in c:
                if t != '_span':
                    rem[t] -= c[t]
            cols.append(c)
            dfs(ci, rem, cols, ncols_max)
            cols.pop()

for ncols in (8, 9):
    best_sol = []
    dfs(0, dict(CNT), [], ncols)
    if best_sol:
        best_sol.sort(key=lambda x: x[0])
        print(f'\n=== {ncols} columns: {len(best_sol)} solutions, best width {best_sol[0][0]:.1f}')
        for tot, cols in best_sol[:5]:
            print(f'  width={tot:.1f}: ' + ' | '.join(
                ','.join(f'{t}x{n}' for t, n in sorted(c.items()) if t != '_span') for c in cols))
