"""B05-2_POOL1 chip layout planner: 6 columns rot=90, row spacing per pair."""
import json, sys
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\tools\b05_2_work')
from geom import GEO, BOARD_H, BOARD_W, EDGE

X_FIRST_PAD = 240.0       # first column left pad centre (header right pads at x=145)
X_LAST_PAD_MAX = 3401.0   # right pad centre limit -> keeps 394mil corridor to LED (B05-1 geometry)
Y_TOP_EXTRA = 12.0
ROW_MIN = 84.0
ROW_MARGIN = 20.0

COLUMNS = [
    ['U13001', 'U5012'],               # HCT541 addr buffer + HC85 comparator
    ['U5014', 'U5013'],                # HC157 mux (8 links to U5012) + HC85
    ['U5015', 'U5010'],                # HC157 + 273 latch (8 links)
    ['U5011', 'U5017'],                # 574 out-buffer + 273 latch (9 links)
    ['U5020', 'U5021', 'U5024', 'U5025'],   # HC283 adders
    ['U5026', 'U5027', 'U5028'],            # HC161 counter chain
]

def row_gap(a, b):
    return max(ROW_MIN, GEO[a]['vh'] + GEO[b]['vh'] + ROW_MARGIN)

def col_height(col):
    h = GEO[col[0]]['L'] + GEO[col[0]]['vh'] + EDGE
    for a, b in zip(col, col[1:]):
        h += GEO[a]['L'] + GEO[b]['L'] + row_gap(a, b)
    h += GEO[col[-1]]['L'] + GEO[col[-1]]['vh'] + EDGE
    return h

def build():
    W = [max(GEO[d]['W'] for d in c) for c in COLUMNS]
    hh = [max(GEO[d]['hh'] for d in c) for c in COLUMNS]
    H = [col_height(c) for c in COLUMNS]
    assert all(h <= BOARD_H - 20 for h in H), H
    # x: even distribution of extra width between columns
    xc = [0.0] * len(COLUMNS)
    xc[0] = X_FIRST_PAD + W[0]
    min_gaps = [hh[i] + hh[i+1] + 6.0 + 15.0 for i in range(len(COLUMNS)-1)]
    for i in range(1, len(COLUMNS)):
        xc[i] = xc[i-1] + W[i-1] + min_gaps[i-1] + W[i]
    extra = (X_LAST_PAD_MAX - W[-1] - xc[-1]) / (len(COLUMNS) - 1)
    extra = max(0.0, extra)
    for i in range(1, len(COLUMNS)):
        xc[i] += extra * i
    # y: all columns start at top with small stagger to break pad alignment
    ys = []
    for i, col in enumerate(COLUMNS):
        y0 = -(GEO[col[0]]['L'] + GEO[col[0]]['vh'] + EDGE + Y_TOP_EXTRA)
        arr = [y0]
        for a, b in zip(col, col[1:]):
            arr.append(arr[-1] - (GEO[a]['L'] + GEO[b]['L'] + row_gap(a, b)))
        ys.append(arr)
    return W, hh, H, xc, ys, extra

if __name__ == '__main__':
    W, hh, H, xc, ys, extra = build()
    print('extra x per gap = %.2f' % extra)
    for i, col in enumerate(COLUMNS):
        print('c%d x=%8.2f W=%6.2f hh=%5.2f height=%7.1f slack=%6.1f  %s' % (
            i+1, xc[i], W[i], hh[i], H[i], BOARD_H-H[i],
            ', '.join('%s@%.1f' % (d, ys[i][j]) for j, d in enumerate(col))))
    print('col x gaps:', ' '.join('%.1f' % (xc[i+1]-xc[i]) for i in range(len(xc)-1)))
    plan = []
    for i, col in enumerate(COLUMNS):
        for j, d in enumerate(col):
            plan.append([d, round(xc[i], 2), round(ys[i][j], 2), 90])
    # bounds check
    for i, col in enumerate(COLUMNS):
        top_edge = ys[i][0] + GEO[col[0]]['L'] + GEO[col[0]]['vh']
        bot_edge = ys[i][-1] - GEO[col[-1]]['L'] - GEO[col[-1]]['vh']
        print('c%d pad edges: %.1f from top, %.1f from bottom; left pad x=%.1f right=%.1f' % (
            i+1, -top_edge, BOARD_H + bot_edge, xc[i]-hh[i], xc[i]+hh[i]))
    json.dump({'board': 'B05-2_POOL1', 'units': 'mil', 'rotation': 90,
               'columns': [{'col': i+1, 'x': round(xc[i], 2), 'W': W[i],
                            'members': [{'des': d, 'x': round(xc[i], 2), 'y': round(ys[i][j], 2), 'rot': 90}
                                        for j, d in enumerate(col)]}
                           for i, col in enumerate(COLUMNS)],
               'plan': plan}, open('chip_plan.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    lines = '\n'.join("  ['%s',%s,%s,%s]," % (d, x, y, r) for d, x, y, r in plan)
    js = """const TARGET = '36b476940e3fda9d';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
%s
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for (const c of comps) byDes[c.getState_Designator()] = c;
let n = 0; const miss = [];
for (const [des, x, y, rot] of plan) {
  const c = byDes[des];
  if (!c) { miss.push(des); continue; }
  const a = c.toAsync(); a.setState_X(x); a.setState_Y(y); a.setState_Rotation(rot);
  await a.done(); n++;
}
return { placed: n, missing: miss, total: plan.length };
""" % lines
    open('s06_place_chips.js', 'w', encoding='utf-8').write(js)
    print('wrote s06_place_chips.js')
