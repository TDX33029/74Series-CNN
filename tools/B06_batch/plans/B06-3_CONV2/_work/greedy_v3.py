#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06-3_CONV2 第三次布局：增量式"大跳跃"贪心求解器。
每次把一个芯片搬到全局网格中最优位置（rot=0/90），直到硬约束全 0。
纯离线，只写候选 layout.json。
"""
import json, sys, time, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import solve_v3 as S

N = S.N
U = S.U
CLEAR = 6.0
EDGE = 11.8
MASK = S.upadm

# 固定层1焊盘
FX, FY, FR, FN = S.fpx, S.fpy, S.fpr, S.fpn
# SMD
SPX, SPY, SPR, SPN = S.spx, S.spy, S.spr, S.spn
X0, Y0B, X1, Y1B = S.X0, S.Y0B, S.X1, S.Y1B

# 候选网格
XS = np.arange(210, 3141, 40)
YS = np.arange(-3050, -119, 40)
CAND = [(xx, yy, rr) for rr in (0, 90) for xx in XS for yy in YS]
print('candidates per chip', len(CAND), flush=True)

def single_pads(i, x, y, rot):
    """返回该芯片焊盘绝对坐标/半径/net (masked)."""
    delta = np.deg2rad(rot - 90.0)
    cs = np.cos(delta); sn = np.sin(delta)
    ox = S.upad[i]*cs + S.upady[i]*sn
    oy = -S.upad[i]*sn + S.upady[i]*cs
    m = MASK[i]
    return x+ox[m], y+oy[m], S.upadr[i][m], S.upadn[i][m]

def single_rect(i, x, y, rot):
    r90 = (rot == 90)
    w = S.UW[i] if r90 else S.UL[i]
    h = S.UL[i] if r90 else S.UW[i]
    return (x-w/2, y-h/2, x+w/2, y+h/2)

def others_data(i, x, y, rot):
    """预计算除芯片 i 之外所有层1焊盘/本体（候选扫描时固定不变）。"""
    oxs=[]; oys=[]; ors=[]; ons=[]
    rects=[]
    for k in range(N):
        if k == i: continue
        kx, ky, kr, kn = single_pads(k, x[k], y[k], rot[k])
        oxs.append(kx); oys.append(ky); ors.append(kr); ons.append(kn)
        rects.append(single_rect(k, x[k], y[k], rot[k]))
    OPX = np.concatenate(oxs+[FX]); OPY = np.concatenate(oys+[FY])
    OPR = np.concatenate(ors+[FR]); OPN = np.concatenate(ons+[FN])
    rects += [(a,b,c,d) for (a,b,c,d,_) in S.fbody]
    RA = np.array(rects)
    return OPX,OPY,OPR,OPN,RA

def move_score(i, nx, ny, nrot, od):
    """把芯片 i 移到 (nx,ny,nrot) 后，仅计算与之相关的硬违规量(加权)。"""
    OPX,OPY,OPR,OPN,RA = od
    px, py, pr, pn = single_pads(i, nx, ny, nrot)
    dx = px[:,None]-OPX[None,:]; dy = py[:,None]-OPY[None,:]
    gap = np.sqrt(dx*dx+dy*dy) - pr[:,None]-OPR[None,:]
    sm = ~((pn[:,None]>0)&(OPN[None,:]>0)&(pn[:,None]==OPN[None,:]))
    pad_hard = np.sum(np.maximum(0.0, CLEAR-gap[sm]))
    # 本体
    a = single_rect(i, nx, ny, nrot)
    ox = np.minimum(a[2],RA[:,2])-np.maximum(a[0],RA[:,0])
    oy = np.minimum(a[3],RA[:,3])-np.maximum(a[1],RA[:,1])
    ov = np.sum(np.where((ox>0)&(oy>0), ox*oy, 0.0))
    cy1=(a[1]+a[3])/2; hl1=(a[3]-a[1])/2
    cy2=(RA[:,1]+RA[:,3])/2; hl2=(RA[:,3]-RA[:,1])/2
    gc = np.abs(cy1-cy2)-(hl1+hl2)
    bgap = np.sum(np.where((ox>-40)&~((ox>0)&(oy>0))&(gc<8), 8-gc, 0.0))
    # 越界
    ed = np.sum(np.maximum(0.0, X0+EDGE-(px-pr)))+np.sum(np.maximum(0.0, (px+pr)-(X1-EDGE)))
    ed += np.sum(np.maximum(0.0, Y0B+EDGE-(py-pr)))+np.sum(np.maximum(0.0, (py+pr)-(Y1B-EDGE)))
    # TH-SMD
    tdx = px[:,None]-SPX[None,:]; tdy = py[:,None]-SPY[None,:]
    tg = np.sqrt(tdx*tdx+tdy*tdy) - pr[:,None]-SPR[None,:]
    tsm = ~((pn[:,None]>0)&(SPN[None,:]>0)&(pn[:,None]==SPN[None,:]))
    th_real = np.sum(np.maximum(0.0, -tg[tsm]))
    th_close = np.sum(np.maximum(0.0, 8.0-tg[tsm]))
    score = pad_hard*0.8+ed*0.8+ov*0.003+th_real*1.5+bgap*0.025+th_close*0.03
    return score, (pad_hard, ed, ov, th_real, bgap, th_close)

def conflicting_chips(x, y, rot):
    """返回有本体重叠的芯片索引集合。"""
    ds = list(S.evaluate(x,y,rot)[2].keys())
    conf=set()
    rects=[single_rect(i,x[i],y[i],rot[i]) for i in range(N)]
    for i in range(N):
        for j in range(i+1,N):
            a,b=rects[i],rects[j]
            ox=min(a[2],b[2])-max(a[0],b[0]); oy=min(a[3],b[3])-max(a[1],b[1])
            if ox>0 and oy>0 and ox*oy>4:
                conf.add(i);conf.add(j)
    return conf

def run(iters=40, start='v2', out='greedy_candidate.json'):
    if start=='v2':
        x,y,r=S.seed_from('tools/B06_batch/plans/B06-3_CONV2/layout_v2_failed.json')
    elif start=='grid9':
        x,y,r=S.seed_grid(9)
    else:
        x,y,r=S.seed_from(start)
    S.print_state('start',x,y,r)
    t0=time.time()
    for it in range(iters):
        E,hard,d = S.evaluate(x,y,r)
        print(f'it{it}: E={E:.1f} hard={hard:.1f} ov={d["ov_area"]:.0f} '
              f'padh={d["pad_hard"]:.1f} thr={d["th_real"]:.1f} t={time.time()-t0:.0f}s',flush=True)
        if hard < 1e-9:
            print('>>> 硬约束全0，停止',flush=True);break
        conf = conflicting_chips(x,y,r)
        pool = sorted(conf) if conf else list(range(N))
        best=None
        for i in pool:
            od = others_data(i, x, y, r)
            for (nx,ny,nr) in CAND:
                sc,_ = move_score(i,nx,ny,nr,od)
                if best is None or sc<best[0]:
                    best=(sc,i,nx,ny,nr)
        sc,i,nx,ny,nr = best
        # 只在能降低总分时接受
        od_best = others_data(i, x, y, r)
        base=move_score(i,x[i],y[i],r[i],od_best)[0]
        if sc >= base-1e-6:
            print(f'  无改进 (best={sc:.2f} base={base:.2f})，尝试随机扰动',flush=True)
            rng=np.random.default_rng(1000+it)
            i=int(rng.choice(pool)); nx=float(rng.uniform(210,3140)); ny=float(rng.uniform(-3050,-120))
            nr=float(rng.choice([0,90]))
        x[i],y[i],r[i]=nx,ny,nr
        print(f'  moved {U[i]["des"]} -> ({nx:.0f},{ny:.0f},{nr:.0f}) score={sc:.2f}',flush=True)
    S.print_state('final',x,y,r)
    S.save_layout(x,y,r,'tools/B06_batch/plans/B06-3_CONV2/_work/'+out)

def _self_score(i,px,py,pr_,x,y,rot):
    return move_score(i,px,py,pr_,x,y,rot)[0]

if __name__=='__main__':
    iters=int(sys.argv[1]) if len(sys.argv)>1 else 40
    start=sys.argv[2] if len(sys.argv)>2 else 'v2'
    out=sys.argv[3] if len(sys.argv)>3 else 'greedy_candidate.json'
    run(iters,start,out)
