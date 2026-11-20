import json, math, sys, itertools
import numpy as np
sys.path.insert(0,r'D:/Document/tempPrj/74Series-CNN/tools/b04_4_work')
from layout_model import cs, chip_pads, bbox, pad_dist, y_ext, y_c, x_ext

BW,BH=3937.0079,3228.3465
COLS=[
 (385,  ['U7003','U7004','U7009','U7011']),
 (777,  ['U7024','U7025','U7038','U7040']),
 (1169, ['U7036','U7034','U7042','U7026']),
 (1561, ['U7031','U7032','U7029','U7028']),
 (1953, ['U7030','U7033','U7027','U7035']),
 (2345, ['U7037','U7006','U7007','U7124']),
 (2737, ['U7005','U7010','U7012']),
 (3137, ['U7008','U7020','U7021']),
 (3545, ['U7023','U7155','U7157']),
]
def col_pads(x, des_list, off):
    """returns list of (x,y,kind,w,h) with first chip top edge at -12-off"""
    y=None; prev=None; pads=[]
    for des in des_list:
        ye=y_ext(des)
        y = (-12-off-ye) if y is None else y-(y_c(prev)+y_c(des)+80)
        for p in chip_pads(des,x,y): pads.append(p)
        prev=des
    return pads

def col_plan(x, des_list, off):
    y=None; prev=None; out=[]
    for des in des_list:
        ye=y_ext(des)
        y = (-12-off-ye) if y is None else y-(y_c(prev)+y_c(des)+80)
        out.append((des,x,round(y,3))); prev=des
    return out

HDR=[(x,-70-100*i,'C',63,63) for x in (45,145) for i in range(32)]
def padarr(p): return np.array(p[:2])

def dists(padsA,padsB):
    """min pad distance between two lists using scalar exact fn"""
    m=1e9
    for a in padsA:
        for b in padsB:
            d=pad_dist(a,b)
            if d<m: m=d
    return m

def evaluate(offs, verbose=False):
    allp=[col_pads(x,dl,o) for (x,dl),o in zip(COLS,offs)]
    mind=1e9; worst=None
    # header vs col0
    d=dists(allp[0],HDR)
    if d<mind: mind=d; worst=('HDR','c1')
    for i in range(len(allp)-1):
        d=dists(allp[i],allp[i+1])
        if d<mind: mind=d; worst=(COLS[i][1][0],COLS[i+1][1][0])
    # within column
    for i,(x,dl) in enumerate(COLS):
        for j in range(len(allp[i])):
            pass
    # edges
    edge=1e9; ew=None
    for i,(x,dl) in enumerate(COLS):
        for d,px,py in col_plan(x,dl,offs[i]):
            bb=bbox(chip_pads(d,px,py))
            e=min(bb[0], BW-bb[1], bb[3], -BH-bb[2] if False else (bb[2]+BH))
            # top distance = bb[3] (y max) since y<=0; bottom = bb[2]+BH
            e=min(bb[0], BW-bb[1], -bb[3], bb[2]+BH)
            if e<edge: edge=e; ew=(d,round(e,2),[round(v,1) for v in bb])
    return mind,worst,edge,ew

# initial: offsets from 0..90 to maximize adjacent clearance
best_off=None;best_score=-1e9
import random
random.seed(0)
offs=[0]*9
for improve in range(30):
    changed=False
    for i in range(9):
        cur=offs[i]; best=(cur,-1e9)
        for cand in range(max(0,cur-30),min(120,cur+30)+1,5):
            t=offs[:]; t[i]=cand
            # local score: vs neighbors + edge
            loc=1e9
            pi=col_pads(COLS[i][0],COLS[i][1],cand)
            if i>0: loc=min(loc,dists(pi,col_pads(COLS[i-1][0],COLS[i-1][1],t[i-1])))
            if i<8: loc=min(loc,dists(pi,col_pads(COLS[i+1][0],COLS[i+1][1],t[i+1])))
            if i==0: loc=min(loc,dists(pi,HDR))
            # edges
            for d,px,py in col_plan(COLS[i][0],COLS[i][1],cand):
                bb=bbox(chip_pads(d,px,py))
                loc=min(loc,bb[0],BW-bb[1],-bb[3],bb[2]+BH)
            if loc>best[1]: best=(cand,loc)
        if best[0]!=cur: offs[i]=best[0]; changed=True
    if not changed: break
m,w,e,ew=evaluate(offs)
print('offsets',offs)
print('min pad distance',round(m,2),w)
print('min edge',round(e,2),ew)
plan={}
for (x,dl),o in zip(COLS,offs):
    for d,px,py in col_plan(x,dl,o): plan[d]=(px,py)
json.dump({k:[round(v[0],2),round(v[1],2)] for k,v in plan.items()},open(r'D:/Document/tempPrj/74Series-CNN/tools/b04_4_work/chip_plan.json','w'),indent=1)
for (x,dl),o in zip(COLS,offs):
    print('--- col x=%.1f off=%d'%(x,o))
    for d,px,py in col_plan(x,dl,o):
        bb=bbox(chip_pads(d,px,py))
        print(f'   {d:7s} y={py:9.2f} bbox x[{bb[0]:6.1f},{bb[1]:6.1f}] y[{bb[2]:8.1f},{bb[3]:8.1f}]')
