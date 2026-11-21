#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06-3_CONV2：确定性 9 列装箱布局生成器（全竖向），再做间隙微调。"""
import sys, os, json
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import solve_v3 as S

N=S.N; U=S.U
# 每片焊盘 y 最大偏移
DYMAX = np.max(np.abs(S.upady), axis=1)
RAD = np.max(S.upadr, axis=1)
XCOLS = [210,570,930,1290,1650,2010,2370,2730,3060]  # 9 列, pitch 360

def pack(cap=3152, maxn=4):
    order=sorted(range(N), key=lambda i:-S.UL[i])
    cols=[[] for _ in XCOLS]
    for i in order:
        best=None
        for c in range(len(cols)):
            if len(cols[c])>=maxn: continue
            used=sum(S.UL[j] for j in cols[c])+(len(cols[c]))*10
            if used+S.UL[i]+10<=cap:
                if best is None or len(cols[c])<len(cols[best]): best=c
        if best is None:
            # 放宽
            cand=[c for c in range(len(cols)) if len(cols[c])<maxn]
            best=min(cand,key=lambda c:sum(S.UL[j] for j in cols[c]))
        cols[best].append(i)
    return cols

def place(cols, gap=12, stagger=50):
    x=np.zeros(N);y=np.zeros(N);r=np.full(N,90.0)
    for c,members in enumerate(cols):
        # 列内从上到下按 y 偏移需求排序：先长后短
        members=sorted(members,key=lambda i:-S.UL[i])
        off = 0 if c%2==0 else stagger
        cur = -58.0 - off
        for k,i in enumerate(members):
            cy = cur - S.UL[i]/2
            x[i]=XCOLS[c]; y[i]=cy; r[i]=90.0
            cur = cy - S.UL[i]/2 - gap
        # 若底部越界则整列上移
        bot = min(y[i]-DYMAX[i] for i in members)
        if bot < -3228+11.8+min(RAD[i] for i in members)+2:
            shift = (-3228+11.8+min(RAD[i] for i in members)+2)-bot
            for i in members: y[i]+=shift
    return x,y,r

if __name__=='__main__':
    for gap in (12,8,6,4,2):
        cols=pack()
        print('gap',gap,'col sizes',[len(c) for c in cols],'lengths',[round(sum(S.UL[i] for i in c)) for c in cols])
        x,y,r=place(cols,gap=gap)
        E,h,d=S.evaluate(x,y,r)
        print('  E=%.1f hard=%.1f ov=%.0f padh=%.1f edge=%.1f thr=%.1f feasible=%s'%(
            E,h,d['ov_area'],d['pad_hard'],d['edge_def'],d['th_real'],S.feasible(x,y,r)))
    # 存最佳可行/最小 hard
    best=None
    for gap in range(2,16):
        for st in (0,25,50,75):
            cols=pack(); x,y,r=place(cols,gap=gap,stagger=st)
            E,h,d=S.evaluate(x,y,r)
            if best is None or (h,E)<(best[0],best[1]): best=(h,E,x.copy(),y.copy(),r.copy(),gap,st,d)
    print('BEST hard=%.1f E=%.1f gap=%d st=%d ov=%.0f padh=%.1f edge=%.1f thr=%.1f'%(
        best[0],best[1],best[5],best[6],best[7]['ov_area'],best[7]['pad_hard'],
        best[7]['edge_def'],best[7]['th_real']))
    S.save_layout(best[2],best[3],best[4],'tools/B06_batch/plans/B06-3_CONV2/_work/construct_candidate.json')
