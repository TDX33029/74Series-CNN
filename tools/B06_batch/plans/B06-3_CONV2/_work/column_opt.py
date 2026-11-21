#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06-3_CONV2：结构化列分配优化器。
在位形层面搜索"哪些芯片在哪一列/列内顺序/列偏移/列x"，
本体重叠由堆叠构造天然为0，只优化同层焊盘间隙/越界/异层。
"""
import sys, os, json, time, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import solve_v3 as S

N=S.N
DYMAX=np.max(np.abs(S.upady),axis=1)
RAD=np.max(S.upadr,axis=1)

def initial(cap=3150):
    order=sorted(range(N),key=lambda i:-S.UL[i])
    cols=[[] for _ in range(9)]
    for i in order:
        cand=[c for c in range(9) if len(cols[c])<4 and
              sum(S.UL[j] for j in cols[c])+len(cols[c])*10+S.UL[i]+10<=cap]
        if not cand: cand=[c for c in range(9) if len(cols[c])<4]
        c=min(cand,key=lambda c:len(cols[c]))
        cols[c].append(i)
    return cols

def build(cols, offs, xs, gap=10):
    x=np.zeros(N);y=np.zeros(N);r=np.full(N,90.0)
    for c,mem in enumerate(cols):
        mem=sorted(mem,key=lambda i:-S.UL[i])
        cur=-58.0-offs[c]
        for i in mem:
            cy=cur-S.UL[i]/2
            x[i]=xs[c];y[i]=cy;cur=cy-S.UL[i]/2-gap
        bot=min(y[i]-DYMAX[i] for i in mem)
        lo=-3228+11.8+min(RAD[i] for i in mem)+2
        if bot<lo:
            sh=lo-bot
            for i in mem:y[i]+=sh
    return x,y,r

def state_score(cols,offs,xs):
    x,y,r=build(cols,offs,xs)
    E,h,d=S.evaluate(x,y,r)
    return h,E,x,y,r,d

def run(iters=20000, out='col_opt.json'):
    rng=np.random.default_rng(77)
    cols=initial();offs=[0,50,0,50,0,50,0,50,0]
    xs=[198.0+369.0*c for c in range(9)]
    h,E,x,y,r,d=state_score(cols,offs,xs)
    print('start hard=%.1f ov=%.0f padh=%.1f edge=%.1f'%(h,d['ov_area'],d['pad_hard'],d['edge_def']),flush=True)
    besth,bestE=h,E
    bestcols=[list(c) for c in cols];bestoffs=list(offs);bestxs=list(xs)
    t0=time.time()
    for it in range(iters):
        T=8.0*(0.02/8.0)**(it/iters)
        # 提议
        ncols=[list(c) for c in cols];noffs=list(offs);nxs=list(xs)
        op=int(rng.integers(0,5))
        if op==0: # 交换两列芯片
            ca,cb=int(rng.integers(0,9)),int(rng.integers(0,9))
            if ca==cb or not ncols[ca] or not ncols[cb]:continue
            ia=int(rng.integers(0,len(ncols[ca])));ib=int(rng.integers(0,len(ncols[cb])))
            ncols[ca][ia],ncols[cb][ib]=ncols[cb][ib],ncols[ca][ia]
        elif op==1: # 列偏移
            c=int(rng.integers(0,9));noffs[c]+=int(rng.choice([-25,-15,15,25]))
        elif op==2: # 列x微调
            c=int(rng.integers(0,9));nxs[c]+=float(rng.choice([-8,-4,4,8]))
            nxs[c]=min(max(nxs[c],180),3160)
        elif op==3: # 列内反转
            c=int(rng.integers(0,9));ncols[c].reverse()
        else: # 相邻列x同步微调（保持间距）
            c=int(rng.integers(0,8));dx=float(rng.choice([-6,-3,3,6]))
            nxs[c]+=dx;nxs[c+1]+=dx
            nxs[c]=min(max(nxs[c],180),3160);nxs[c+1]=min(max(nxs[c+1],180),3160)
        h2,E2,x2,y2,r2,d2=state_score(ncols,noffs,nxs)
        if h2<=h or rng.random()<math.exp(-min(50,(h2-h)/max(T,1e-9))):
            cols,offs,xs,h,E,x,y,r,d=ncols,noffs,nxs,h2,E2,x2,y2,r2,d2
            if (h2,E2)<(besth,bestE):
                besth,bestE=h2,E2
                bestcols=[list(c) for c in cols];bestoffs=list(offs);bestxs=list(xs)
        if (it+1)%2000==0:
            print('  it=%d T=%.3f best_hard=%.2f best_E=%.1f ov=%.0f padh=%.1f t=%.0fs'%(
                it+1,T,besth,bestE,state_score(bestcols,bestoffs,bestxs)[5]['ov_area'],
                state_score(bestcols,bestoffs,bestxs)[5]['pad_hard'],time.time()-t0),flush=True)
            if besth<1e-9:
                print('>>> 硬约束全0!',flush=True);break
    x,y,r=build(bestcols,bestoffs,bestxs)
    S.print_state('best',x,y,r)
    S.save_layout(x,y,r,'tools/B06_batch/plans/B06-3_CONV2/_work/'+out)

if __name__=='__main__':
    iters=int(sys.argv[1]) if len(sys.argv)>1 else 20000
    out=sys.argv[2] if len(sys.argv)>2 else 'col_opt.json'
    run(iters,out)
