import json, sys, math
from collections import deque
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/B06_batch/route_b062')
import manual_router2 as m
sys.path.insert(0, r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch')
from route_targeted import build_seed

dump=json.load(open(r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/applied/B04-1_CONV1/_retry_before.json',encoding='utf-8'))
r=m.Router(dump)
r.seed_plan(build_seed(dump,{'C1_ACC21','DATA1'}))

def cell_block_reason(net,l,ix,iy):
    idx=iy*r.nx+ix
    own_t,own_v=r.own_sets(net)
    reasons=[]
    c=r.pad_count_track[l][idx]
    if c:
        # find which pads cover this cell
        d=[]
        for p in r.pads:
            if l not in p.layers: continue
            cc=r._pad_cells(p,m.PAD_MARGIN)
            if not cc: continue
            ix0,ix1,iy0,iy1,D=cc
            if ix0<=ix<=ix1 and iy0<=iy<=iy1 and D[iy-iy0,ix-ix0] < m.PAD_MARGIN+2.0:
                d.append(p.des+'.'+str(p.pin)+'('+str(p.net)+')')
        if not (idx in own_t[l] and c==1): reasons.append('padmask:'+','.join(d))
    v=r.occ_track[l][idx]
    if v!=0 and v!=r.net_val[net]:
        # find segment
        hits=[]
        for s in r.segs[l]:
            pass
        reasons.append('occtrack:%d'%v)
    return reasons

for des,pin in [('U7123','17'),('U7050','5')]:
    p=[q for q in r.nets['DATA1'] if q.des==des and q.pin==pin][0]
    print('===',des,pin,'ix,iy',p.ix,p.iy,'layers',p.layers,'x,y',p.x,p.y)
    for l in range(r.NL):
        row=[]
        for dx,dy in [(1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)]:
            ix,iy=p.ix+dx,p.iy+dy
            idx=iy*r.nx+ix
            c=r.pad_count_track[l][idx]; v=r.occ_track[l][idx]
            own_t,own_v=r.own_sets('DATA1')
            blocked=(c and not (idx in own_t[l] and c==1)) or (v!=0 and v!=r.net_val['DATA1'])
            row.append('B' if blocked else '.')
        print('  layer',l,'neighbors', ''.join(row))
