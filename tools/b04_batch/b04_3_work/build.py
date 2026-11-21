#!/usr/bin/env python3
"""Column-based constructive layout builder + quick feasibility probe."""
import sys, json, copy
sys.path.insert(0,'tools/b04_batch/b04_3_work')
from geom import *

def ch_of(d, rot):
    _,_,_,_,_,_ = SPAN[d]
    pw,ph,bl,bw,sw,sh = SPAN[d]
    return pw if rot!=90 else max(ph,bl or 0)  # constraint height per simulate.py

def ph_of(d, rot):
    pw,ph,bl,bw,sw,sh = SPAN[d]
    return pw if rot!=90 else ph  # pad half-height*2 per simulate.py

def mk_layout(cols, gap=12.0):
    """cols: list of (x, top_y, [des...], gap_override_or_None, rot_override_or_None)."""
    lay={}
    for spec in cols:
        x,top,ds,g,ro = spec
        g = gap if g is None else g
        ys=[]
        cy=min(top, -11.8-ph_of(ds[0],90 if ro is None else ro)/2-2)
        for i,d in enumerate(ds):
            rot = 90 if ro is None else ro
            if i>0:
                prev=ds[i-1]
                cy -= (ch_of(prev,rot)+ch_of(d,rot))/2 + g
            ys.append((d,cy,rot))
        # bottom pad check -> shift whole column up
        mb=min(y-ph_of(d,rot)/2 for d,y,rot in ys)
        if mb < -3228+11.8+1:
            dy=(-3228+11.8+1)-mb
            ys=[(d,y+dy,rot) for d,y,rot in ys]
        for d,y,rot in ys:
            lay[d]={'x':x,'y':round(y,2),'rot':rot,'layer':1}
    return lay

def show(lay):
    v=violations(lay,detail=True)
    print('violations:',{k:v[k] for k in ['c1','c2','c3','c4','c5']},'pen',round(v['pen']))
    for t in v['detail'][:30]:
        print('  ',t)
    return v

if __name__=='__main__':
    # Trial A: reference structure, fix gaps, keep 2 bottom as rot=90 fat at bottom of c2/c4
    # c1 PDIP20x3; c2 1 PDIP28 + fat; c3 2 PDIP28; c4 1 PDIP28 + fat; c5-7 DIP16x4
    A=[
      (386.3,-500,['U7065','U7066','U7112'],10,None),
      (951.1,-800,['U7081','U7073'],10,None),   # fat U7073 rot=90
      (1666.2,-800,['U7082','U7083'],10,None),
      (2231.0,-800,['U7084','U7098'],10,None),  # fat U7098 rot=90
      (2634.6,-405,['U7103','U7104','U7089','U7090'],8,None),
      (3024.8,-455,['U7093','U7094','U7068','U7074'],8,None),
      (3412.7,-405,['U7069','U7075','U7070','U7076'],8,None),
    ]
    print('=== TRIAL A (21 chips, rot90 fat) ===')
    lay=mk_layout(A)
    show(lay)
