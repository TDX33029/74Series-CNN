#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06-3_CONV2：从近优解出发，用小步长坐标下降消除残余本体重叠。"""
import sys, os, json, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
import solve_v3 as S

N=S.N

def overlaps(x,y,rot):
    r90=(rot==90)
    w=np.where(r90,S.UW,S.UL); h=np.where(r90,S.UL,S.UW)
    x0=x-w/2; y0=y-h/2; x1=x+w/2; y1=y+h/2
    out=[]
    for i in range(N):
        for j in range(i+1,N):
            ox=min(x1[i],x1[j])-max(x0[i],x0[j])
            oy=min(y1[i],y1[j])-max(y0[i],y0[j])
            if ox>0 and oy>0 and ox*oy>4:
                out.append((i,j,ox*oy,ox,oy))
    out.sort(key=lambda t:-t[2])
    return out

def run(src='refine_r3.json', iters=40, out='repaired.json'):
    import json as J
    d=J.load(open('tools/B06_batch/plans/B06-3_CONV2/_work/'+src,encoding='utf-8'))
    x=np.array([d[c['des']]['x'] for c in S.U]);y=np.array([d[c['des']]['y'] for c in S.U])
    r=np.array([d[c['des']]['rot'] for c in S.U])
    E,h,det=S.evaluate(x,y,r);print('start E=%.2f hard=%.3f ov=%.0f padh=%.2f'%(E,h,det['ov_area'],det['pad_hard']),flush=True)
    t0=time.time()
    deltas=[0,0.02,-0.02,0.05,-0.05,0.1,-0.1,0.2,-0.2,0.5,-0.5,
            1,-1,2,-2,4,-4,6,-6,10,-10,16,-16,24,-24,40,-40]
    for it in range(iters):
        E,h,det=S.evaluate(x,y,r)
        ov=overlaps(x,y,r)
        print('it%d hard=%.3f ov=%.0f padh=%.2f pairs=%d t=%.0fs'%(it,h,det['ov_area'],det['pad_hard'],len(ov),time.time()-t0),flush=True)
        if h<1e-9:
            print('>>> PASS 硬约束全0',flush=True);break
        if not ov:
            print('>>> 本体已无重叠，但仍有其它硬违规',flush=True);break
        # 收集最近重叠涉及的芯片
        pool=[]
        for i,j,_,_,_ in ov[:5]:
            pool.extend([i,j])
        pool=list(dict.fromkeys(pool))
        best=(h,E,None,None,None,None)
        for i in pool:
            for dx in deltas:
                for dy in deltas:
                    if dx==0 and dy==0: continue
                    xn=x.copy();yn=y.copy();rn=r.copy()
                    xn[i]+=dx;yn[i]+=dy
                    xn[i]=min(max(xn[i],180),3320);yn[i]=min(max(yn[i],-3070),-90)
                    E2,h2,d2=S.evaluate(xn,yn,rn)
                    # 先按 hard 再按 E 排序
                    if (h2,E2)<(best[0],best[1]):
                        best=(h2,E2,i,xn[i],yn[i],r[i])
        if best[2] is None or (best[0]>=h-1e-9 and best[1]>=E-1e-9):
            print('  无改进，结束',flush=True);break
        h2,E2,i,nx,ny,nr=best
        x[i],y[i],r[i]=nx,ny,nr
        print('  move %s -> (%.1f,%.1f,%.0f) hard %.3f->%.3f'%(S.U[i]['des'],nx,ny,nr,h,h2),flush=True)
    S.print_state('final',x,y,r)
    S.save_layout(x,y,r,'tools/B06_batch/plans/B06-3_CONV2/_work/'+out)

if __name__=='__main__':
    src=sys.argv[1] if len(sys.argv)>1 else 'refine_r3.json'
    iters=int(sys.argv[2]) if len(sys.argv)>2 else 40
    out=sys.argv[3] if len(sys.argv)>3 else 'repaired.json'
    run(src,iters,out)
