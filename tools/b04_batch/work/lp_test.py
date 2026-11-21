#!/usr/bin/env python3
"""LP test: given a column assignment and vertical packing, minimize x-span with
per-chip x variables under exact pairwise constraints (simulate.py model)."""
import numpy as np
from scipy.optimize import linprog
import sys

T = {
    'A': (192.3, 1019.7, 486.0),  # PDIP20
    'B': (176.4, 803.1, 381.5),   # DIP16 L20.4
    'C': (181.5, 779.5, 381.5),   # DIP16 L19.8
    'D': (181.5, 787.4, 331.5),   # DIP14
    'E': (342.6, 1456.7, 685.5),  # PDIP28
}
# chip list: (name, type)
CHIPS = [
    ('U7049','A'),('U7052','A'),('U7053','A'),
    ('U7054','A'),('U7059','A'),('U7060','A'),
    ('U7051','B'),('U7055','B'),('U7056','B'),('U7057','B'),
    ('U7058','B'),('U7061','B'),('U7062','B'),('U7063','B'),
    ('U7064','B'),('U7067','B'),
    ('U7085','C'),('U7086','C'),('U7087','C'),('U7088','C'),('U7186','D'),
    ('U7077','E'),('U7078','E'),('U7079','E'),('U7080','E'),
]
COLS = [['A','A','A'],['E','E'],['E','E'],['A','A','A'],
        ['B','B','B'],['B','B','B','B'],['B','B','B','C'],['C','C','C','D']]
MARGIN = 6.0

def ypack(col):
    """center y positions, top aligned to -11.8-VH, min gaps (L sums)."""
    Vs = [T[t][2] for t in col]
    ytop = -11.8 - max(Vs)  # use largest VH at top? we can choose; use min for more room
    ytop = -11.8 - min(Vs)
    ys = [ytop]
    for i in range(1, len(col)):
        ys.append(ys[-1] - (T[col[i-1]][1] + T[col[i]][1]) / 2)
    return ys

def solve():
    xs = {}
    ys = {}
    idx = {}
    k = 0
    for ci, col in enumerate(COLS):
        yc = ypack(col)
        for j, t in enumerate(col):
            name = f'c{ci}_{j}_{t}'
            idx[name] = k; k += 1
            ys[name] = yc[j]
    n = k
    # LP: minimize x_max - x_min -> minimize span variable s with x_i - x_1 <= s etc.
    # Simpler: minimize sum of consecutive column spans? Use variables x_i (n) + s.
    # constraints: x_j - x_i >= d  ->  -x_j + x_i <= -d
    # board: x_i >= 182.5+HW -> -x_i <= -(182.5+HW)
    #        x_i <= 3763.45-HW
    # s >= x_max_edge - x_min_edge where edge = x +/- HW. Use x_max_edge and x_min_edge vars.
    A_ub = []; b_ub = []
    for ci in range(len(COLS)-1):
        for i in range(len(COLS[ci])):
            for j in range(len(COLS[ci+1])):
                ni = f'c{ci}_{i}_{COLS[ci][i]}'
                nj = f'c{ci+1}_{j}_{COLS[ci+1][j]}'
                HW1, L1, V1 = T[COLS[ci][i]]
                HW2, L2, V2 = T[COLS[ci+1][j]]
                # if y overlap in constraint rect (height L), need x gap
                if abs(ys[ni]-ys[nj]) < (L1+L2)/2 - 1e-6:
                    d = HW1+HW2+MARGIN
                    row = np.zeros(n+3)
                    row[idx[ni]] = 1; row[idx[nj]] = -1
                    A_ub.append(row); b_ub.append(-d)
    # board x constraints
    for name, i in idx.items():
        t = name.split('_')[-1]
        HW = T[t][0]
        row = np.zeros(n+3); row[i] = -1
        A_ub.append(row); b_ub.append(-(182.5+HW))
        row = np.zeros(n+3); row[i] = 1
        A_ub.append(row); b_ub.append(3763.45-HW)
    # s >= x_i+HW_i - (x_j-HW_j) for all i,j -> x_i - x_j - s <= -HW_i-HW_j
    sidx = n
    for name1, i in idx.items():
        HW1 = T[name1.split('_')[-1]][0]
        for name2, j in idx.items():
            HW2 = T[name2.split('_')[-1]][0]
            row = np.zeros(n+3); row[i]=1; row[j]=-1; row[sidx]=-1
            A_ub.append(row); b_ub.append(-HW1-HW2)
    c = np.zeros(n+3); c[sidx] = 1
    res = linprog(c, A_ub=np.array(A_ub), b_ub=np.array(b_ub),
                  bounds=[(None,None)]*n+[(0,None)]*3, method='highs')
    print('LP status:', res.message)
    if res.success:
        print('MIN SPAN (left pad edge -> right pad edge):', round(res.x[sidx],2))
        print('limit:', 3763.45-182.5)
        print('FEASIBLE' if res.x[sidx] <= 3763.45-182.5+1e-3 else 'INFEASIBLE')
        # print column x
        for ci, col in enumerate(COLS):
            vals = [res.x[idx[f'c{ci}_{j}_{t}']] for j,t in enumerate(col)]
            print(' col',ci, [round(v,1) for v in vals])
    return res

if __name__ == '__main__':
    solve()
