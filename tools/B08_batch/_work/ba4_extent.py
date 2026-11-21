#!/usr/bin/env python3
import json,math,sys
p='tools/B08_batch/plans/B08-4_FC1/sim_dump.json'
d=json.load(open(p,encoding='utf-8'))
cs={c['des']:c for c in d['comps'] if c.get('des')}

def hw(pp):
    pa=pp['pad']; w,h=pa[1],pa[2]
    prot=abs(pp.get('prot',pp.get('rotation',0)) or 0)%180
    return (h/2) if prot==90 else (w/2)
def hh(pp):
    pa=pp['pad']; w,h=pa[1],pa[2]
    prot=abs(pp.get('prot',pp.get('rotation',0)) or 0)%180
    return (w/2) if prot==90 else (h/2)

print('=== per-chip x extent E and y extent ey ===')
E={};EY={}
for des,c in sorted(cs.items()):
    if not des.startswith('U'):continue
    e=max(abs(pp['x']-c['x'])+hw(pp) for pp in c['pins'])
    ey=max(abs(pp['y']-c['y'])+hh(pp) for pp in c['pins'])
    E[des]=e;EY[des]=ey
    print('%-7s E=%6.2f ey=%6.2f  fp=%s'%(des,e,ey,c['fp']))

COLS=[
 ['U9133','U9142','U9143'],
 ['U9017','U9018','U9021','U9022'],
 ['U9004','U9035','U9036'],
 ['U9029','U9030','U9033','U9034'],
 ['U9009','U9011','U9025'],
 ['U9007','U9008','U9132','U9145'],
 ['U9010','U9109','U9110'],
 ['U9026','U9001','U9006','U9084'],
 ['U9013','U9113','U9114'],
]
print('\n=== column max E and required spacing (margin 12) ===')
tot=0
for i,col in enumerate(COLS):
    m=max(E[x] for x in col)
    print('col%d maxE=%.2f  chips=%s'%(i,m,','.join('%s:%.1f'%(x,E[x]) for x in col)))
    if i>0:
        prev=max(E[x] for x in COLS[i-1])
        req=prev+m+12
        tot+=req
        print('   gap %d-%d required %.2f'%(i-1,i,req))
print('TOTAL required span (8 gaps): %.2f'%tot)
print('available from x=385 (left) to x=3327 (right):',3327-385)
# Q/R x
for des in ['Q8012','R8023','R8065','RP1']:
    c=cs[des]
    print(des,'x=',c['x'],'pad hw=',max(hw(pp) for pp in c['pins']))
