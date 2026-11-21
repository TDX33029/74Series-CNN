#!/usr/bin/env python3
"""Targeted probe: fix 22 vertical chips in valid columns, grid-search the 2 bottom chips."""
import sys, copy, itertools
sys.path.insert(0,'tools/b04_batch/b04_3_work')
from geom import *
from build import mk_layout

# 22 vertical chips in 7 columns, generous gaps (no overlaps expected)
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
print('BASE 22-chip violations:',{k:violations(base)[k] for k in ['c1','c2','c3','c4','c5']})
print('BASE detail:',violations(base,detail=True)['detail'][:10])

best=None
for rot in (0,90):
  for x in range(300,3701,50):
    for y in range(-3100,-199,50):
      lay=copy.deepcopy(base)
      lay['U7073']={'x':x,'y':y,'rot':rot,'layer':1}
      lay['U7098']={'x':x+780 if x+780<3700 else x-780,'y':y,'rot':rot,'layer':1}
      v=violations(lay)
      score=sum(v[k] for k in ['c1','c2','c3','c4','c5'])
      if best is None or score<best[0]:
        best=(score,rot,x,y,{k:v[k] for k in ['c1','c2','c3','c4','c5']})
  # also both at same x (stacked vertically)
  for x in range(300,3701,50):
    for y in range(-3100,-599,50):
      lay=copy.deepcopy(base)
      lay['U7073']={'x':x,'y':y,'rot':rot,'layer':1}
      lay['U7098']={'x':x,'y':y-800,'rot':rot,'layer':1}
      v=violations(lay)
      score=sum(v[k] for k in ['c1','c2','c3','c4','c5'])
      if best is None or score<best[0]:
        best=(score,rot,x,y,{k:v[k] for k in ['c1','c2','c3','c4','c5']})
print('BEST placement of 2 bottom chips:',best)
