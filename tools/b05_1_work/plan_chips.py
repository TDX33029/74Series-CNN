"""B05-1_POOL1 chip layout planner v2 (rot=90 vertical columns, per-pair row spacing)."""
import json, math
from geom import GEO, BOARD_H, BOARD_W, EDGE

X_FIRST_PAD = 225.0
X_LAST_PAD_MAX = 3401.0
Y_TOP_EXTRA = 18.0
ROW_MIN = 80.0
ROW_MARGIN = 20.0

COLUMNS = [
    ['U5022', 'U5023', 'U5018', 'U5019'],
    ['U5016', 'U5030', 'U5031', 'U5032'],
    ['U5029', 'U5041', 'U5044', 'U5042'],
    ['U5005', 'U5006', 'U5007'],
    ['U5001', 'U5002', 'U5003', 'U5004'],
    ['U5039', 'U5033', 'U5034', 'U5035'],
    ['U5008', 'U5036', 'U5037', 'U5038'],
    ['U5009', 'U5040', 'U5043', 'U5045'],
]

def row_gap(a, b):
    return max(ROW_MIN, GEO[a]['vh'] + GEO[b]['vh'] + ROW_MARGIN)

def col_props(col):
    W = max(GEO[d]['W'] for d in col)
    hh = max(GEO[d]['hh'] for d in col)
    span = sum(GEO[a]['L'] + row_gap(a, b) + GEO[b]['L'] for a, b in zip(col, col[1:]))
    e_top = GEO[col[0]]['L'] + GEO[col[0]]['vh'] + EDGE
    e_bot = GEO[col[-1]]['L'] + GEO[col[-1]]['vh'] + EDGE
    return dict(W=W, hh=hh, span=span, avail=BOARD_H - e_top - e_bot, e_top=e_top, e_bot=e_bot)

def build():
    props = [col_props(c) for c in COLUMNS]
    total_2W = sum(2 * p['W'] for p in props)
    min_gaps = [props[i]['hh'] + props[i+1]['hh'] + 6.0 for i in range(len(props) - 1)]
    avail_gap = (X_LAST_PAD_MAX - X_FIRST_PAD) - total_2W
    extra = (avail_gap - sum(min_gaps)) / (len(props) - 1)
    gaps = [g + extra for g in min_gaps]
    xs = [X_FIRST_PAD + props[0]['W']]
    for i in range(1, len(props)):
        xs.append(xs[-1] + props[i-1]['W'] + gaps[i-1] + props[i]['W'])
    ys = []
    for i, col in enumerate(COLUMNS):
        y = [-(props[i]['e_top'] + Y_TOP_EXTRA)]
        for a, b in zip(col, col[1:]):
            y.append(y[-1] - (GEO[a]['L'] + row_gap(a, b) + GEO[b]['L']))
        ys.append(y)
    return props, gaps, xs, ys, extra

if __name__ == '__main__':
    props, gaps, xs, ys, extra = build()
    print(f'extra per x-gap = {extra:.2f}')
    for i, col in enumerate(COLUMNS):
        p = props[i]
        print(f'c{i+1}: x={xs[i]:8.2f} W={p["W"]:7.2f} span={p["span"]:7.1f} avail={p["avail"]:7.1f} slack={p["avail"]-p["span"]:6.1f}')
        print('     ' + ', '.join(f'{d}@{ys[i][j]:.1f}' for j, d in enumerate(col)))
    print('x gaps:', ' '.join(f'{g:.1f}' for g in gaps))
    print('last right pad centre:', round(xs[-1] + props[-1]['W'], 2))
    for i, col in enumerate(COLUMNS):
        te = ys[i][0] + GEO[col[0]]['L'] + GEO[col[0]]['vh']
        be = ys[i][-1] - GEO[col[-1]]['L'] - GEO[col[-1]]['vh']
        print(f'c{i+1} pad edges: top {-te:6.1f} from top, bottom {BOARD_H + be:6.1f} from bottom')
    plan = []
    for i, col in enumerate(COLUMNS):
        for j, d in enumerate(col):
            plan.append([d, round(xs[i], 2), round(ys[i][j], 2), 90])
    json.dump({'board': 'B05-1_POOL1', 'units': 'mil', 'rotation': 90,
               'columns': [{'col': i + 1, 'x': round(xs[i], 2), 'W': props[i]['W'],
                            'members': [{'des': d, 'x': round(xs[i], 2), 'y': round(ys[i][j], 2), 'rot': 90}
                                        for j, d in enumerate(col)]} for i, col in enumerate(COLUMNS)],
               'plan': plan}, open('chip_plan.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    lines = '\n'.join(f"  ['{d}',{x},{y},{r}]," for d, x, y, r in plan)
    js = """const TARGET = 'dac4249e06312b35';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
%s
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {};
for (const c of comps) byDes[c.getState_Designator()] = c;
let n = 0; const miss = [];
for (const [des, x, y, rot] of plan) {
  const c = byDes[des];
  if (!c) { miss.push(des); continue; }
  const a = c.toAsync();
  a.setState_X(x); a.setState_Y(y); a.setState_Rotation(rot);
  await a.done();
  n++;
}
return { placed: n, missing: miss, total: plan.length };
""" % lines
    open('s06_place_chips.js', 'w', encoding='utf-8').write(js)
