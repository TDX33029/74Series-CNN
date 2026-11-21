#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""阶段A确定性生成：列间距使跨列焊盘水平净距天然>=10mil，且本体零重叠。纯离线。"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from gaplib import CS, L, W, ideal_y
from fastgap import U_DES, min_gap

IDX = {d: i for i, d in enumerate(U_DES)}
# x 按"跨列焊盘水平净距>=10mil + 本体零重叠"确定
COLX = [380.0, 778.0, 1326.0, 1858.0, 2394.0, 2768.0, 3142.0, 3516.0]
COLS = [
    ['U9038','U9037','U9046'],                       # c1 PDIP20x3 (高J)
    ['U9039','U9040','U9045'],                       # c2 PDIP20x3
    ['U9065','U9066'],                               # c3 PDIP28x2
    ['U9063','U9064'],                               # c4 PDIP28x2
    ['U9072','U9073','U9079','U9074'],               # c5 DIP16(L19.8)x4
    ['U9041','U9042','U9043'],                       # c6 DIP16(L20.4)x3
    ['U9044','U9047','U9048'],                       # c7 DIP16(L20.4)x3
    ['U9186','U9050','U9049','U9071'],               # c8 混合x4
]
flat=[d for c in COLS for d in c]
assert len(flat)==24 and len(set(flat))==24 and set(flat)==set(U_DES)
IDEAL = ideal_y()
IDEAL['U9063']=IDEAL['U9064']=-2295.0
IDEAL['U9071']=-1258.9

x=np.zeros(24); y=np.zeros(24)
for ci,col in enumerate(COLS):
    cx=COLX[ci]
    order=sorted(col, key=lambda d: -(IDEAL[d] if IDEAL.get(d) is not None else -9999))
    gap = 8.0 if len(col)>=4 else 10.0
    # 先按理想y堆叠
    yy = IDEAL.get(order[0]) if IDEAL.get(order[0]) is not None else -2295.0
    pos={}
    for k,d in enumerate(order):
        pos[d]=yy
        if k<len(order)-1:
            yy = yy-(L[d]+L[order[k+1]])/2-gap
    top=max(pos[d]+L[d]/2 for d in col)
    bot=min(pos[d]-L[d]/2 for d in col)
    # 整体平移入板框(上边<=-11.8, 下边>=-3216.2)
    if top > -11.8:
        sh=-11.8-top
    elif bot < -3216.2:
        sh=-3216.2-bot
    else:
        sh=0.0
    for d in col:
        oi=IDX[d]; x[oi]=cx; y[oi]=round(pos[d]+sh,2)

g,p,_=min_gap(x,y)
print('min U-U pad gap = %.4f  %s<->%s'%(g,U_DES[p[0]],U_DES[p[1]]))
# 本体间隙/越界自检
bm={}
for d in U_DES:
    oi=IDX[d]; bm[d]=(x[oi]-W[d]/2,y[oi]-L[d]/2,x[oi]+W[d]/2,y[oi]+L[d]/2)
ov=0
for i in range(24):
    for j in range(i+1,24):
        a,b=bm[U_DES[i]],bm[U_DES[j]]
        ox=min(a[2],b[2])-max(a[0],b[0]); oy=min(a[3],b[3])-max(a[1],b[1])
        if ox>0 and oy>0 and ox*oy>4:
            ov+=1; print(' BODY OV',U_DES[i],U_DES[j],round(ox,2),round(oy,2))
print('body overlaps',ov)
json.dump({'x':x.tolist(),'y':y.tolist(),'min_gap':g,'cols':[[cx,col] for cx,col in zip(COLX,COLS)]},
          open('scratch_b083_offline/A_clean_result.json','w',encoding='utf-8'))
for ci,col in enumerate(COLS):
    print(' c%d x=%.1f: %s'%(ci+1,COLX[ci],' '.join('%s(%.1f)'%(d,y[IDX[d]]) for d in sorted(col,key=lambda d:-y[IDX[d]]))))
