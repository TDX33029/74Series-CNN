#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""诊断：在 y 不变前提下测试列 x 平移，检查本体重叠/U-U净距/TH-SMD/越界。纯离线。"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from plan_A import COLS, NC, IDX, decode, U_DES, min_gap, PHW, PHL, TB, BB, XL, XR
from gaplib import L, W

A = json.load(open('scratch_b092_offline/A_result.json', encoding='utf-8'))  # 原始 11.30 解（未被fix改写?）
print('A_result min_gap', A['min_gap'])
# 用 A_final 的 y（fix_body2 可能改写过，检查）
AF = json.load(open('scratch_b092_offline/A_final.json', encoding='utf-8'))
print('A_final min_gap', AF['min_gap'], 'x0', [round(v,1) for v in AF['x0']])

def make_v(xcols, ychip):
    v = list(xcols)
    for ci, col in enumerate(COLS):
        v.append(max(ychip[IDX[d]] for d in col))
    for ci, col in enumerate(COLS):
        ys = sorted([ychip[IDX[d]] for d in col], reverse=True)
        for k in range(len(col)-1):
            v.append(ys[k]-ys[k+1]-(L[col[k]]+L[col[k+1]])/2.0)
    return np.array(v, dtype=float)

BB_D = [d for col in COLS for d in col]
BW = np.array([W[d]/2.0 for d in BB_D]); BL = np.array([L[d]/2.0 for d in BB_D])
OWN = np.array([IDX[d] for d in BB_D])
def body_overlap(x, y):
    cx=x[OWN]; cy=y[OWN]; out=[]
    for i in range(len(BB_D)):
        for j in range(i+1,len(BB_D)):
            ox=min(cx[i]+BW[i],cx[j]+BW[j])-max(cx[i]-BW[i],cx[j]-BW[j])
            oy=min(cy[i]+BL[i],cy[j]+BL[j])-max(cy[i]-BL[i],cy[j]-BL[j])
            if ox>0 and oy>0 and ox*oy>0:
                out.append((BB_D[i],BB_D[j],round(ox,2),round(oy,2),round(ox*oy,1)))
    return out

def evaluate(xcols, ychip, label):
    v = make_v(xcols, ychip)
    x,y,gaps = decode(v)
    r = min_gap(x,y,with_obs=True)
    bo = body_overlap(x,y)
    ob=0
    for d in U_DES:
        i=IDX[d]
        if y[i]+PHL[d]>TB or y[i]-PHL[d]<BB or x[i]-PHW[d]<XL or x[i]+PHW[d]>XR: ob+=1
    print('%-28s UU=%7.3f (%s<->%s) TH-SMD=%6.2f body=%d out=%d' % (
        label, r[0], U_DES[r[1][0]], U_DES[r[1][1]], r[2], len(bo), ob))
    for p in bo[:5]: print('    BODY', p)
    return r,bo

# 原始 y（用 A_result 的 y，未受优化破坏）
ychip = AF['y']
base = [375.5, 739.6, 1118.7, 1538.7, 1921.2, 2466.6, 2853.3, 3258.3]
evaluate(base, ychip, 'baseline')
for c4,c6 in [(1520,2456),(1500,2456),(1500,2450),(1495,2450),(1505,2450),(1490,2440)]:
    xx = base.copy(); xx[3]=c4; xx[5]=c6
    evaluate(xx, ychip, 'C4=%d C6=%d'%(c4,c6))
