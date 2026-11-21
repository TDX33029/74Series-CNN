#!/usr/bin/env python3
"""生成 B02_TIMING 布局方案：保持列分配，列内按排针理想y(转正)排序，统一12mil本体间隙。"""
import json

info = json.load(open('tools/B02_batch/plan_work/uinfo.json', encoding='utf-8'))
board = json.load(open('tools/B02_batch/data/B02_TIMING_board.json', encoding='utf-8'))
comps = {c['des']: c for c in board['comps']}

GAP = 12.0
# 每列: (x, [des 自上而下(按排针理想y转正后升序)], 首片中心y基准)
COLS = [
    (260,  ['U2009','U2005'], 500),   # 排针连接最多(6+4)靠最左; ideal 2390<2515
    (960,  ['U2001'],         900),   # 大芯片28脚, 居中对齐 U2002(500)/U2003(1522)
    (1670, ['U2002','U2003','U2004'], 500),  # ideal 2465<2665, U2004无排针置底
    (2320, ['U2006','U2007'], 500),   # ideal 2665, U2007无排针置底
    (2990, ['U2010','U2008','U2011'], 500),  # ideal 2265置顶; U2008强连U2006/7居中; U2011置底
]

layout = {}
gap_report = []
for x, seq, y0 in COLS:
    cy = y0
    prev = None
    for i, des in enumerate(seq):
        ii = info[des]
        if i > 0:
            cy = cy + (info[prev]['body_y'] + ii['body_y']) / 2 + GAP
        c = comps[des]
        layout[des] = {
            'x': x, 'y': round(cy, 1),
            'rot': c['rot'], 'layer': c['layer'],
        }
        if prev:
            gap_report.append((prev, des, x, round(cy - layout[prev]['y'] - (info[prev]['body_y']+ii['body_y'])/2, 2)))
        prev = des

out = 'tools/B02_batch/plans/B02_TIMING/layout.json'
json.dump(layout, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('写出', out)
print('\n=== 列内相邻本体间隙(应≈12mil, 无0紧贴) ===')
for a,b,x,g in gap_report:
    print(f'  x={x}: {a}(y{layout[a]["y"]}) <-> {b}(y{layout[b]["y"]})  body_gap={g} mil')
print('\n=== 布局坐标 ===')
for des in sorted(layout):
    print(f'  {des}: x={layout[des]["x"]} y={layout[des]["y"]} rot={layout[des]["rot"]} layer={layout[des]["layer"]}')
