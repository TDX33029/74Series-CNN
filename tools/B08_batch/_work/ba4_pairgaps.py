#!/usr/bin/env python3
import json,math,sys
d=json.load(open(sys.argv[1],encoding='utf-8'))
comps=[c for c in d['comps'] if c.get('des','').startswith('U')]
P=[]
for c in comps:
    for p in c['pins']:
        pa=p['pad'];r=max(pa[1],pa[2])/2
        P.append((p['x'],p['y'],r,c['des'],p['net']))
from collections import defaultdict
res=defaultdict(lambda:1e9)
for i in range(len(P)):
    x1,y1,r1,d1,n1=P[i]
    for j in range(i+1,len(P)):
        x2,y2,r2,d2,n2=P[j]
        if d1==d2:continue
        if n1 and n2 and n1==n2:continue
        g=math.hypot(x1-x2,y1-y2)-r1-r2
        k=tuple(sorted([d1,d2]))
        res[k]=min(res[k],g)
for k,v in sorted(res.items(),key=lambda t:t[1])[:30]:
    print('%.2f %s<->%s'%(v,k[0],k[1]))
