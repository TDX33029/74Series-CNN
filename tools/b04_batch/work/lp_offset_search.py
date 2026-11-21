#!/usr/bin/env python3
"""Search over column vertical offsets; for each, solve LP for min x-span.
If any layout fits x-span <= 3580.95, an all-vertical 8-col solution exists."""
import numpy as np, random, itertools
from scipy.optimize import linprog
from collections import Counter

T={'A':(192.3,1019.7,486.0),'B':(176.4,803.1,381.5),
   'C':(181.5,779.5,381.5),'D':(181.5,787.4,331.5),'E':(342.6,1456.7,685.5)}
LIM=3580.95

def make_y(col,off):
    Vs=[T[t][2] for t in col]
    y0=-11.8-Vs[0]+off  # choose first chip's VH as top reference
    ys=[y0]
    for i in range(1,len(col)):
        ys.append(ys[-1]-(T[col[i-1]][1]+T[col[i]][1])/2)
    return ys

def solve_span(COLS,offs):
    ys=[];names=[];idx={};k=0
    for ci,col in enumerate(COLS):
        yc=make_y(col,offs[ci])
        # board y check
        if yc[0]+T[col[0]][2]>-11.8+1e-6: return None
        if yc[-1]-T[col[-1]][2]<-3216.2-1e-6: return None
        for j,t in enumerate(col):
            names.append((ci,j,t));ys.append(yc[j]);idx[(ci,j)]=k;k+=1
    ys=np.array(ys);n=k
    A=[];b=[]
    for ci in range(len(COLS)-1):
        for i in range(len(COLS[ci])):
            for j in range(len(COLS[ci+1])):
                t1=COLS[ci][i];t2=COLS[ci+1][j]
                d=(T[t1][1]+T[t2][1])/2
                if abs(ys[idx[(ci,i)]]-ys[idx[(ci+1,j)]]) < d-1e-5:
                    row=np.zeros(n+1);row[idx[(ci,i)]]=1;row[idx[(ci+1,j)]]=-1
                    A.append(row);b.append(-(T[t1][0]+T[t2][0]+6))
    for m,(ci,j,t) in enumerate(names):
        HW=T[t][0]
        row=np.zeros(n+1);row[m]=-1;A.append(row);b.append(-(182.5+HW))
        row=np.zeros(n+1);row[m]=1;A.append(row);b.append(3763.45-HW)
    for a in range(n):
        for c in range(n):
            hw1=T[names[a][2]][0];hw2=T[names[c][2]][0]
            row=np.zeros(n+1);row[a]=1;row[c]=-1;row[n]=-1
            A.append(row);b.append(-hw1-hw2)
    obj=np.zeros(n+1);obj[n]=1
    res=linprog(obj,A_ub=np.array(A),b_ub=np.array(b),bounds=[(None,None)]*n+[(0,None)],method='highs')
    if res.success: return res.x[n]
    return None

if __name__=='__main__':
    random.seed(42)
    assignments=[
      [['A','A','A'],['E','E'],['E','E'],['A','A','A'],['B','B','B'],['B','B','B','B'],['B','B','B','C'],['C','C','C','D']],
      [['A','A','A'],['A','A','A'],['B','B','B','B'],['B','B','B'],['B','B','B','C'],['C','C','C','D'],['E','E'],['E','E']],
      [['E','E'],['A','A','A'],['B','B','B','B'],['B','B','B','C'],['C','C','C','D'],['A','A','A'],['B','B','B'],['E','E']],
    ]
    best=1e9;bcfg=None
    for ai,COLS in enumerate(assignments):
        for trial in range(3000):
            offs=[random.uniform(-30,30) for _ in COLS]
            sp=solve_span(COLS,offs)
            if sp is not None and sp<best:
                best=sp;bcfg=(ai,offs)
                print('best span',round(sp,2),'limit',LIM,'assign',ai,'offs',[round(o,1) for o in offs],flush=True)
    print('FINAL best',best,'feasible' if best<=LIM else 'INFEASIBLE')
