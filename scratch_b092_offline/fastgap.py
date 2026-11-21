#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""向量化 U-U 同层不同net 焊盘净距 + U(TH) 对 Q/R/RP(SMD) 净距。纯离线。"""
import numpy as np
from gaplib import CS, u_pads, pad_r

U_DES = sorted([d for d in CS if d.startswith('U')])
N = len(U_DES)

P_DX, P_DY, P_R, P_NET, P_OWN = [], [], [], [], []
netset = {}
for oi, d in enumerate(U_DES):
    for (px, py, r, net) in u_pads(d, 0, 0, 90):
        P_DX.append(px); P_DY.append(py); P_R.append(r)
        if net not in netset:
            netset[net] = len(netset)
        P_NET.append(netset[net]); P_OWN.append(oi)
P_DX = np.array(P_DX); P_DY = np.array(P_DY); P_R = np.array(P_R)
P_NET = np.array(P_NET); P_OWN = np.array(P_OWN)
OWN_ALL = P_OWN
NP = len(P_DX)

# U-U 跨芯片不同 net 对
iu, ju = np.triu_indices(NP, 1)
mask = (P_OWN[iu] != P_OWN[ju]) & (P_NET[iu] != P_NET[ju])
UU_I, UU_J = iu[mask], ju[mask]
RU, RJ = P_R[UU_I], P_R[UU_J]
OWNU_I, OWNU_J = P_OWN[UU_I], P_OWN[UU_J]

# U(TH) vs Q/R/RP(SMD) 障碍焊盘（来自阶段B结果）
B = __import__('json').load(open('scratch_b092_offline/B_result.json', encoding='utf-8'))
lay = B['layout']
obs = []  # (x,y,r,net)
for des, v in lay.items():
    if not des.startswith(('Q', 'R')):
        continue
    c = CS[des]
    # 阶段B: 器件中心移到 (v.x, v.y)，rot 由 0->90 (delta=90)
    delta = 90 - float(c.get('rot', 0))
    for p in c['pins']:
        ox, oy = p['x'] - c['x'], p['y'] - c['y']
        if abs(delta) > 0.01:
            rx, ry = (-oy, ox)
        else:
            rx, ry = (ox, oy)
        obs.append((v['x'] + rx, v['y'] + ry, pad_r(p), p.get('net') or ''))
OX = np.array([o[0] for o in obs]); OY = np.array([o[1] for o in obs])
OR = np.array([o[2] for o in obs]); ONET = np.array([netset.get(o[3], -1) for o in obs])

# 所有 U 焊盘 vs 所有障碍焊盘（不同 net）
cross_i, cross_j = np.meshgrid(np.arange(NP), np.arange(len(obs)), indexing='ij')
cross_i = cross_i.ravel(); cross_j = cross_j.ravel()
cmask = P_NET[cross_i] != ONET[cross_j]
CI, CJ = cross_i[cmask], cross_j[cmask]


def min_gap(xarr, yarr, with_obs=False):
    """xarr/yarr shape (N,) 每个U中心坐标。返回 (min U-U gap, (oi,oj), [min TH-SMD gap])。"""
    ax = xarr[OWN_ALL] + P_DX
    ay = yarr[OWN_ALL] + P_DY
    dx = ax[UU_I] - ax[UU_J]
    dy = ay[UU_I] - ay[UU_J]
    gap = np.sqrt(dx*dx + dy*dy) - RU - RJ
    k = int(np.argmin(gap))
    res = [float(gap[k]), (int(OWNU_I[k]), int(OWNU_J[k]))]
    if with_obs:
        ddx = ax[CI] - OX[CJ]
        ddy = ay[CI] - OY[CJ]
        g2 = np.sqrt(ddx*ddx + ddy*ddy) - P_R[CI] - OR[CJ]
        res.append(float(np.min(g2)))
    return res

if __name__ == '__main__':
    x = np.array([3267.0]*N)  # dummy
    print('U pads', NP, 'UU pairs', len(UU_I), 'obs pads', len(obs), 'cross pairs', len(CI))
