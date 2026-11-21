#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""同封装列内按排针理想y重排（几何不变，仅交换同名标签）。纯离线。"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from gaplib import CS, ideal_y
from plan_A import COLS, IDX

A=json.load(open('scratch_b092_offline/A_best.json',encoding='utf-8'))
x=A['x']; y=A['y']
IDEAL=ideal_y()
for col in COLS:
    fps={CS[d]['fp'] for d in col}
    if len(fps)!=1:
        print('skip (mixed fp):',col); continue
    ys=sorted([y[IDX[d]] for d in col],reverse=True)
    order=sorted(col,key=lambda d:-(IDEAL.get(d) if IDEAL.get(d) is not None else -99999))
    print('reorder',col,'->',order)
    for d,yy in zip(order,ys):
        y[IDX[d]]=yy
A['y']=y
json.dump(A,open('scratch_b092_offline/A_best.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('saved')
