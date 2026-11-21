#!/usr/bin/env python3
"""Local search from the 5-violation seed, adjusting all chips to reach 0 violations."""
import sys, copy, random, math
sys.path.insert(0,'tools/b04_batch/b04_3_work')
from geom import *
from build import mk_layout
random.seed(7)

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
base['U7073']={'x':1650,'y':-2800,'rot':0,'layer':1}
base['U7098']={'x':2430,'y':-2800,'rot':0,'layer':1}

def score(lay):
    v=violations(lay)
    return sum(v[k] for k in ['c1','c2','c3','c4','c5'])*1e7 + v['pen']

print('seed:',violations(base,detail=True)['detail'][:10])
ds=list(base)
cur=copy.deepcopy(base); cs=score(cur)

T=1e8
for it in range(400000):
    T=max(1e4,T*0.99998)
    old=copy.deepcopy(cur)
    i=random.choice(ds)
    if random.random()<0.8:
        cur[i]['x']+=random.gauss(0,40*(T/1e8)**0.5+2)
        cur[i]['y']+=random.gauss(0,40*(T/1e8)**0.5+2)
    else:
        cur[i]['rot']=90 if cur[i]['rot']!=90 else 0
    cur[i]['x']=max(200,min(3720,cur[i]['x']))
    cur[i]['y']=max(-3220,min(-150,cur[i]['y']))
    ns=score(cur)
    if ns<cs or random.random()<math.exp(-(ns-cs)/T):
        cs=ns
        if it%50000==0:print(f'it{it} score={cs:.3g} cnt={sum(violations(cur)[k] for k in ["c1","c2","c3","c4","c5"])}',flush=True)
    else:
        cur=old
v=violations(cur,detail=True)
print('FINAL cnt:',{k:v[k] for k in ['c1','c2','c3','c4','c5']},'score',cs)
for t in v['detail'][:20]:print(' ',t)
print('bottom:',cur['U7073'],cur['U7098'])
