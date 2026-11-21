#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""后处理: numpy向量化逐列 y 偏移坐标下降, 消除跨列焊盘间隙违规与越界。"""
import json, random, math, numpy as np

ROOT='D:/Document/tempPrj/74Series-CNN'
BOARD=ROOT+'/tools/B06_batch/data/B06-3_CONV2_board.json'
LAYOUT=ROOT+'/tools/B06_batch/plans/B06-3_CONV2/layout.json'
OUT=ROOT+'/tools/B06_batch/plans/B06-3_CONV2/layout.json'
DBG=ROOT+'/tools/B06_batch/plans/B06-3_CONV2/_fix_report.json'

b=json.load(open(BOARD,encoding='utf-8'))
lay=json.load(open(LAYOUT,encoding='utf-8'))
comps={c['des']:c for c in b['comps']}
des_list=sorted(lay.keys())
cols={}
for d in des_list:
    cols.setdefault(round(lay[d]['x']),[]).append(d)
colxs=sorted(cols)

def rel_pads(d):
    c=comps[d]; dx=lay[d]['x']-c['x']; dy=lay[d]['y']-c['y']
    out=[]
    for p in c['pins']:
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        out.append((p['x']+dx,p['y']+dy,r,(p.get('net') or '').upper()))
    return out
base_pads={d:rel_pads(d) for x in colxs for d in cols[x]}

def bounds(x):
    lo,hi=-1e9,1e9
    for d in cols[x]:
        for px,py,r,net in base_pads[d]:
            hi=min(hi,-11.8-2.0-py-r)
            lo=max(lo,-3216.55+2.0-py+r)
    return lo,hi
BND={x:bounds(x) for x in colxs}

# 相邻列焊盘对, 向量化: 存 dx, dy0(=p1y-p2y), rsum, ci, cj(index into shift)
rows=[]
ci_map={x:i for i,x in enumerate(colxs)}
for i in range(len(colxs)-1):
    x1,x2=colxs[i],colxs[i+1]
    P1=[(px,py,r,net) for d in cols[x1] for px,py,r,net in base_pads[d]]
    P2=[(px,py,r,net) for d in cols[x2] for px,py,r,net in base_pads[d]]
    for p1 in P1:
        for p2 in P2:
            if p1[3] and p2[3] and p1[3]==p2[3]: continue
            rows.append((abs(p1[0]-p2[0]), p1[1]-p2[1], p1[2]+p2[2], i, i+1))
DX=np.array([r[0] for r in rows]); DY0=np.array([r[1] for r in rows])
RSUM=np.array([r[2] for r in rows]); CI=np.array([r[3] for r in rows]); CJ=np.array([r[4] for r in rows])
print('相邻列焊盘对数:',len(rows))
shift=np.zeros(len(colxs))

def eval_shift(s):
    dy=DY0+s[CI]-s[CJ]
    gap=np.hypot(DX,dy)-RSUM
    return gap

def clamp_bounds(s):
    """强制每列满足越界(margin 3)"""
    for i,x in enumerate(colxs):
        lo,hi=BND[x]
        lo+=1.0;hi-=1.0  # 额外 1mil 余量
        s[i]=max(lo,min(hi,s[i]))
    return s

def main():
    global shift
    random.seed(7)
    shift=clamp_bounds(shift)
    gap=eval_shift(shift)
    print(f'初始 min_gap={gap.min():.2f} 违规={np.sum(gap<6)}')
    for rnd in range(3):
      for it in range(300):
        ci=random.randrange(len(colxs))
        lo,hi=BND[colxs[ci]]
        cur=shift[ci]
        best=cur; bestmin=gap.min()
        for cand in [cur-3,cur-1.5,cur-0.5,cur+0.5,cur+1.5,cur+3,random.uniform(lo,hi)]:
            cand=max(lo,min(hi,cand))
            shift[ci]=cand
            g=eval_shift(shift)
            m=g.min()
            # 目标: 先最大化 min_gap, 再最小化违规数
            nv=np.sum(g<6)
            score=(m,-nv)
            if m>bestmin+1e-9 or (abs(m-bestmin)<1e-9 and nv<np.sum(gap<6)):
                bestmin=m;best=cand;gap=g
        shift[ci]=best;gap=eval_shift(shift)
    shift=clamp_bounds(shift)
    gap=eval_shift(shift)
    print(f'优化后 min_gap={gap.min():.2f} 违规={np.sum(gap<6)}')
    print('BND示例 1512:',BND.get(1512),'shift=',shift[colxs.index(1512)] if 1512 in colxs else None)
    print('shifts:',{x:round(shift[i],1) for i,x in enumerate(colxs)})
    for i,x in enumerate(colxs):
        for d in cols[x]:
            lay[d]['y']=round(lay[d]['y']+shift[i],2)
    json.dump(lay,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    json.dump({'shift':{x:float(shift[i]) for i,x in enumerate(colxs)},'min_gap':float(gap.min()),
               'nviol':int(np.sum(gap<6))},open(DBG,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('wrote',OUT)

if __name__=='__main__':main()
