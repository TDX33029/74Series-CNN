#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""合成完整 layout.json = 阶段A(U) + 阶段B(LED/Q/R/RP)。纯离线。"""
import json, sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

A = json.load(open('scratch_b092_offline/A_best.json', encoding='utf-8'))
B = json.load(open('scratch_b092_offline/B_result.json', encoding='utf-8'))
OUT = 'tools/B09_batch/plans/B09-2_FC2/layout.json'

from gaplib import L, CS
from fastgap import U_DES
IDX = {d: i for i, d in enumerate(U_DES)}
layout = {}
for d in U_DES:
    i = IDX[d]
    layout[d] = {'x': round(A['x'][i],2), 'y': round(A['y'][i],2), 'rot': 90, 'layer': 1}
# B 部分（LED/Q/R/RP）
for d, v in B['layout'].items():
    layout[d] = {'x': round(v['x'],2), 'y': round(v['y'],2), 'rot': v['rot'], 'layer': v['layer']}

json.dump(layout, open(OUT,'w',encoding='utf-8'), ensure_ascii=False, indent=1)
print('wrote', OUT, 'entries', len(layout),
      '(U%d LED%d Q%d R%d RP%d)' % (
        len([d for d in layout if d.startswith('U')]),
        len([d for d in layout if d.startswith('LED')]),
        len([d for d in layout if d.startswith('Q')]),
        len([d for d in layout if d.startswith('R') and not d.startswith('RP')]),
        len([d for d in layout if d.startswith('RP')])))
# 列本体间隙自检
print('column body gaps:')
for ci, col in enumerate(A['cols']):
    gaps = []
    for k in range(len(col)-1):
        gaps.append(round(A['y'][IDX[col[k]]]-A['y'][IDX[col[k+1]]]-(L[col[k]]+L[col[k+1]])/2.0,2))
    print(' C%d x=%.1f gaps=%s' % (ci+1, A['x0'][ci], gaps))
