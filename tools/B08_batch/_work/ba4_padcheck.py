#!/usr/bin/env python3
"""Exact axis-aligned pad outer-edge clearance check (true-DRC-shaped).
For every pad pair of different components: if |dx| < hw1+hw2+MARGIN and y-ranges overlap
(|dy| < hh1+hh2), it is a conflict.
"""
import json,math,sys
p=sys.argv[1] if len(sys.argv)>1 else 'tools/B08_batch/plans/B08-4_FC1/sim_dump.json'
MARGIN=float(sys.argv[2]) if len(sys.argv)>2 else 12.0
d=json.load(open(p,encoding='utf-8'))
P=[]
for c in d['comps']:
    if not c.get('des'):continue
    for pp in c['pins']:
        pa=pp['pad'];w,h=pa[1],pa[2]
        prot=abs(pp.get('rot',pp.get('rotation',0)) or 0)%180
        hw,hh=(h/2,w/2) if prot==90 else (w/2,h/2)
        P.append((pp['x'],pp['y'],hw,hh,pp['net'],c['des'],pp['n']))
conf=[];mingap_x=1e9;worst=None
for i in range(len(P)):
    x1,y1,hw1,hh1,n1,d1,nn1=P[i]
    for j in range(i+1,len(P)):
        x2,y2,hw2,hh2,n2,d2,nn2=P[j]
        if d1==d2:continue
        dx=abs(x1-x2);dy=abs(y1-y2)
        xgap=dx-(hw1+hw2);ygap=dy-(hh1+hh2)
        if ygap<0:
            if xgap<mingap_x:mingap_x=xgap;worst=(d1,nn1,d2,nn2,round(dx,1),round(dy,1))
            if xgap<MARGIN:
                if n1 and n2 and n1==n2:continue
                conf.append((round(xgap,2),d1,nn1,d2,nn2,round(dx,1),round(dy,1)))
conf.sort()
print('MARGIN=%.1f mil | y-projections-overlap pad pairs: conflicts(xgap<%.1f)=%d'%(MARGIN,MARGIN,len(conf)))
print('min horizontal outer-edge gap among y-overlapping pairs = %.3f mil  (%s)'%(mingap_x,worst))
for c in conf[:15]:print('   xgap=%.2f %s_%s <-> %s_%s dx=%.1f dy=%.1f'%c)
sys.exit(1 if conf else 0)
