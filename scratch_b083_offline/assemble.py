#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合成最终 layout.json（阶段A+B）。纯离线，不碰EDA。"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fastgap import U_DES
from gen_B import build

A = json.load(open('scratch_b083_offline/A_clean_result.json', encoding='utf-8'))
B, pair_rows, led_y = build()
assert len(A['x']) == 24 and len(U_DES) == 24

layout = {}
for i, d in enumerate(U_DES):
    layout[d] = {'x': round(A['x'][i], 2), 'y': round(A['y'][i], 2), 'rot': 90, 'layer': 1}
for d, v in B.items():
    layout[d] = v

# 校验：固定对象不在 layout 中；条目数 106 = 24U+21LED+20Q+40R+1RP
assert len(layout) == 106, len(layout)
assert 'J20703' not in layout
out = 'tools/B08_batch/plans/B08-3_FC1/layout.json'
json.dump(layout, open(out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('wrote', out, 'entries', len(layout))
print('U min gap (A):', A['min_gap'])
json.dump({'pair_rows': pair_rows, 'led_y': led_y},
          open('scratch_b083_offline/B_meta.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
