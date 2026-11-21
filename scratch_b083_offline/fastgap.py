#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""向量化 U-U 同层不同net 焊盘净距计算（numpy），供优化器高速调用。纯离线。"""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from gaplib import CS, u_pads, L, W

U_DES = sorted([d for d in CS if d.startswith('U')])
N = len(U_DES)

# 预计算每个 U 的焊盘：局部偏移(dx,dy)、半径、net id
P_DX, P_DY, P_R, P_NET, P_OWN = [], [], [], [], []
netset = {}
for oi, d in enumerate(U_DES):
    pads = u_pads(d, 0, 0, 90)  # 以原点为中心的局部坐标
    for (px, py, r, net) in pads:
        P_DX.append(px); P_DY.append(py); P_R.append(r)
        if net not in netset:
            netset[net] = len(netset)
        P_NET.append(netset[net]); P_OWN.append(oi)
P_DX = np.array(P_DX); P_DY = np.array(P_DY); P_R = np.array(P_R)
P_NET = np.array(P_NET); P_OWN = np.array(P_OWN)
NP = len(P_DX)

# 有效的跨芯片 pair 索引（i<j 且不同 owner 且不同 net）
ii, jj = np.triu_indices(NP, 1)
mask = (P_OWN[ii] != P_OWN[jj]) & (P_NET[ii] != P_NET[jj])
PI, PJ = ii[mask], jj[mask]
RI, RJ = P_R[PI], P_R[PJ]
OWNI, OWNJ = P_OWN[PI], P_OWN[PJ]


def min_gap(xarr, yarr, return_matrix=False):
    """xarr/yarr: shape (N,) 每个U的中心坐标。返回最小净距与 (owner_i,owner_j)。"""
    px = xarr[P_DX_index] if False else None
    # 每个焊盘的绝对坐标
    ax = xarr[OWN_ALL] + P_DX
    ay = yarr[OWN_ALL] + P_DY
    dx = ax[PI] - ax[PJ]
    dy = ay[PI] - ay[PJ]
    dist = np.sqrt(dx * dx + dy * dy)
    gap = dist - RI - RJ
    k = int(np.argmin(gap))
    g = float(gap[k])
    return g, (int(OWNI[k]), int(OWNJ[k])), gap


# OWN_ALL: 每个焊盘属于哪个 U（0..N-1）
OWN_ALL = P_OWN

if __name__ == '__main__':
    import json
    v1 = json.load(open('tools/B08_batch/plans/B08-3_FC1/layout.json', encoding='utf-8'))
    idx = {d: i for i, d in enumerate(U_DES)}
    x = np.array([v1[d]['x'] for d in U_DES])
    y = np.array([v1[d]['y'] for d in U_DES])
    g, pair, _ = min_gap(x, y)
    print('fastgap v1 min = %.4f  %s <-> %s' % (g, U_DES[pair[0]], U_DES[pair[1]]))
