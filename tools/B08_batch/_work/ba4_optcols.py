#!/usr/bin/env python3
"""Optimize 9-column assignment: minimize total x span subject to y-capacity."""
import json,random,math,sys
p='tools/B08_batch/plans/B08-4_FC1/sim_dump.json'
d=json.load(open(p,encoding='utf-8'))
cs={c['des']:c for c in d['comps'] if c.get('des')}
def hw(pp):
    pa=pp['pad'];w,h=pa[1],pa[2];prot=abs(pp.get('prot',pp.get('rotation',0)) or 0)%180
    return h/2 if prot==90 else w/2
def hh(pp):
    pa=pp['pad'];w,h=pa[1],pa[2];prot=abs(pp.get('prot',pp.get('rotation',0)) or 0)%180
    return w/2 if prot==90 else h/2
info={}
for des,c in cs.items():
    if not des.startswith('U'):continue
    e=max(abs(pp['x']-c['x'])+hw(pp) for pp in c['pins'])
    ey=max(abs(pp['y']-c['y'])+hh(pp) for pp in c['pins'])
    # body L
    import re
    m=re.search(r'L([\d.]+)-W([\d.]+)',c['fp']);L=float(m.group(1))*1000/25.4
    info[des]=(e,ey,L/2)
D=list(info)
Y0,Y1=-3216.2,-11.8  # pad-center limits already include edge

def fits(col):
    """check column stack fits in board y; return True/False"""
    n=len(col)
    if n>4:return False
    # min spacing
    seps=[]
    for i in range(n-1):
        a,b=col[i],col[i+1]
        ea,eb=info[a][1],info[b][1];ba,bb=info[a][2],info[b][2]
        seps.append(max(ea+eb+8,ba+bb+1))
    stack=sum(seps)
    # top center <= Y1 - ey_top ; bottom center >= Y0 + ey_bot
    cap=(Y1-info[col[0]][1])-(Y0+info[col[-1]][1])
    return stack<=cap

def span(cols):
    Emax=[max(info[x][0] for x in c) for c in cols]
    return Emax[0]+Emax[-1]+2*sum(Emax[1:-1])+8*12

# initial: greedy assignment by E descending into 9 columns of sizes [3,4,3,4,3,4,3,4,3]
random.seed(3)
order=sorted(D,key=lambda x:-info[x][0])
sizes=[3,4,3,4,3,4,3,4,3]
best=None;bestv=1e9
for restart in range(3000):
    cols=[[] for _ in range(9)]
    od=list(D);random.shuffle(od)
    # assign by round robin weighted by size
    ok=True
    for des in od:
        choices=[i for i in range(9) if len(cols[i])<sizes[i]]
        if not choices:ok=False;break
        # prefer column minimizing resulting maxE, random tie
        ci=random.choice(choices)
        cols[ci].append(des)
    if not ok:continue
    if not all(fits(c) for c in cols):continue
    v=span(cols)
    if v<bestv:bestv=v;best=[list(c) for c in cols]
print('best span with sizes',sizes,':',bestv)
if best:
    for i,c in enumerate(best):
        print('col%d Emax=%.2f'%(i,max(info[x][0] for x in c)),c)
sys.exit(0)
