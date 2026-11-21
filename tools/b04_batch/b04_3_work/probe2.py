#!/usr/bin/env python3
"""Refine placement of the 2 bottom chips: coordinate descent from a grid seed."""
import sys, copy
sys.path.insert(0,'tools/b04_batch/b04_3_work')
from geom import *
from build import mk_layout

BASE=[
 (386.3,-500,['U7065','U7066','U7112'],14,None),
 (951.1,-800,['U7081','U7082'],14,None),
 (1666.2,-800,['U7083','U7084'],14,None),
 (2231.0,-500,['U7071','U7072','U7099'],12,None),
 (2634.6,-405,['U7103','U7104','U7089','U7090'],10,None),
 (3024.8,-455,['U7093','U7094','U7068','U7074'],10,None),
 (3412.7,-405,['U7069','U7075','U7070','U7076'],6,None),
]
base=mk_layout(BASE)

def score(lay):
    v=violations(lay)
    return sum(v[k] for k in ['c1','c2','c3','c4','c5'])*1000 + v['pen']

best=None
# coarse independent grid
for rot1 in (0,90):
 for rot2 in (0,90):
  for x1 in range(400,3601,100):
   for y1 in range(-3100,-199,100):
    lay=copy.deepcopy(base)
    lay['U7073']={'x':x1,'y':y1,'rot':rot1,'layer':1}
    for x2 in (x1-900,x1-450,x1,x1+450,x1+900):
     if not (300<=x2<=3700):continue
     for y2 in (-2900,-2500,-2100,-1700,-1300,-900,-500):
      lay['U7098']={'x':x2,'y':y2,'rot':rot2,'layer':1}
      sc=score(lay)
      if best is None or sc<best[0]:
       best=(sc,rot1,x1,y1,rot2,x2,y2)

print('seed:',best)
# coordinate descent
sc,r1,x1,y1,r2,x2,y2=best
step=400
cur=copy.deepcopy(base)
cur['U7073']={'x':x1,'y':y1,'rot':r1,'layer':1}
cur['U7098']={'x':x2,'y':y2,'rot':r2,'layer':1}
cursc=score(cur)
while step>=2:
    improved=False
    for who in ('U7073','U7098'):
        cx,cy,cr=cur[who]['x'],cur[who]['y'],cur[who]['rot']
        for dx in (-step,0,step):
            for dy in (-step,0,step):
                for nr in (0,90):
                    nx,ny=cx+dx,cy+dy
                    if not(250<=nx<=3720 and -3200<=ny<=-150):continue
                    trial=copy.deepcopy(cur)
                    trial[who]={'x':nx,'y':ny,'rot':nr,'layer':1}
                    ts=score(trial)
                    if ts<cursc-1e-6:
                        cur=trial;cursc=ts;improved=True
    if not improved: step//=2

v=violations(cur,detail=True)
print('final score:',cursc,'counts:',{k:v[k] for k in ['c1','c2','c3','c4','c5']})
for t in v['detail'][:20]:print('  ',t)
print('U7073',cur['U7073'])
print('U7098',cur['U7098'])
