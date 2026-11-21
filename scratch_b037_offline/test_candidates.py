#!/usr/bin/env python3
import sys, copy
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\scratch_b037_offline')
from eval import *

def mk(layout_map):
    """layout_map: des -> (x, y)"""
    return {d:{'x':x,'y':y,'rot':90,'layer':1} for d,(x,y) in layout_map.items()}

ID = dict(IDEAL)
print('IDEAL:', {k:round(v,1) for k,v in ID.items()})

# ---------- 方案A: 5 列各 1 片, 按 npin 从左到右, 各自理想 y ----------
xA = [540, 940, 1340, 1740, 2140]
orderA = sorted(CHIPS, key=lambda d:-NPIN[d])
layA = mk({d:(xA[i], round(ID[d],1)) for i,d in enumerate(orderA)})
print('\n######## 方案A: 5列各1片(全理想y) ########')
print('列顺序:', orderA)
evaluate(layA)

# 换 x 间距 500
xA2=[540,1040,1540,2040,2540]
layA2 = mk({d:(xA2[i], round(ID[d],1)) for i,d in enumerate(orderA)})
print('\n######## 方案A2: 5列 pitch500 ########')
evaluate(layA2)

# ---------- 方案B: 4列 (2,1,1,1), U4043+U4051 同列, gap=12 ----------
GAP=12.0
L=1031.5
pair_top='U4051'; pair_bot='U4043'
# 理想: top -1381.7, bottom -1928.8 -> 差547<1043; 选区间中点
ytop = ((ID[pair_top] + ID[pair_bot]+L+GAP)/2)
ybot = ytop - (L+GAP)
xB=[540,940,1340,1740]
layB = mk({
    pair_top:(xB[0], round(ytop,1)), pair_bot:(xB[0], round(ybot,1)),
    'U4045':(xB[1], round(ID['U4045'],1)),
    'U4052':(xB[2], round(ID['U4052'],1)),
    'U4046':(xB[3], round(ID['U4046'],1)),
})
print('\n######## 方案B: 4列 (U4051/U4043同列 gap12) ########')
evaluate(layB)

# ---------- 方案C: 3列 (2,2,1) ----------
# col0: U4051(top)+U4043(bot); col1: U4045(top)+U4046(bot); col2: U4052
ytop0 = (ID['U4051'] + ID['U4043']+L+GAP)/2; ybot0=ytop0-(L+GAP)
ytop1 = (ID['U4045'] + ID['U4046']+L+GAP)/2; ybot1=ytop1-(L+GAP)
xC=[540,1040,1540]
layC = mk({
    'U4051':(xC[0],round(ytop0,1)), 'U4043':(xC[0],round(ybot0,1)),
    'U4045':(xC[1],round(ytop1,1)), 'U4046':(xC[1],round(ybot1,1)),
    'U4052':(xC[2],round(ID['U4052'],1)),
})
print('\n######## 方案C: 3列 (2,2,1) ########')
evaluate(layC)

# ---------- 方案D: 3列 (2,2,1) 但 pairing 改成 U4046+U4052 ----------
ytop0 = (ID['U4051'] + ID['U4043']+L+GAP)/2; ybot0=ytop0-(L+GAP)
ytop1 = (ID['U4045'] + ID['U4052']+L+GAP)/2; ybot1=ytop1-(L+GAP)
layD = mk({
    'U4051':(xC[0],round(ytop0,1)), 'U4043':(xC[0],round(ybot0,1)),
    'U4045':(xC[1],round(ytop1,1)), 'U4052':(xC[1],round(ybot1,1)),
    'U4046':(xC[2],round(ID['U4046'],1)),
})
print('\n######## 方案D: 3列 (U4051+U4043 / U4045+U4052 / U4046) ########')
evaluate(layD)
