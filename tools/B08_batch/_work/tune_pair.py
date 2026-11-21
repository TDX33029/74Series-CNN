#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""对最佳结构穷举 col5/col6 相位，找 0 冲突组合（精确计数）。"""
import json, re, math

B='tools/B08_batch/data/B08-3_FC1_board.json'
md={c['des']:c for c in json.load(open(B,encoding='utf-8'))['comps']}
S={
 'xs':[375.0,758.2,1138.3,1532.0,1968.8,2348.9,2744.6,3246.9],
 'bins':[['U9040','U9045','U9046'],['U9044','U9047','U9048'],['U9065','U9066'],
         ['U9072','U9073','U9074','U9079'],['U9041','U9042','U9043'],
         ['U9063','U9064'],['U9037','U9038','U9039'],['U9049','U9050','U9186','U9071']],
 'phases':[80.1,49.0,52.7,41.4,22.6,26.5,6.4,2.2],
}
def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4)
CH={}
for bl in S['bins']:
    for d in bl:
        c=md[d]; L,W=fpLW(c['fp'])
        pads=[(p['x']-c['x'],p['y']-c['y'],max(p['pad'][1],p['pad'][2])/2,p.get('net') or '') for p in c['pins']]
        CH[d]=(L,W,pads)
def chips(i,ph):
    bl=S['bins'][i]; out=[]; y=-20.0-ph-CH[bl[0]][0]/2
    for k,d in enumerate(bl):
        L=CH[d][0]
        if k>0:
            Lp=CH[bl[k-1]][0]; gap=8.0 if len(bl)>=4 else (14.0 if (L>=950 or Lp>=950) else 12.0)
            y-=(Lp/2+L/2+gap)
        out.append((d,y))
    return out
def pads(i,cs):
    x=S['xs'][i]; out=[]
    for d,y in cs:
        for dx,dy,r,n in CH[d][2]: out.append((x-dy,y+dx,r,n))
    return out
def cnt_pair(i,j,phi,phj):
    ci=chips(i,phi); cj=chips(j,phj)
    pi=pads(i,ci); pj=pads(j,cj)
    n=0; mg=99
    for a in pi:
        for b2 in pj:
            if a[3] and b2[3] and a[3]==b2[3]: continue
            g=math.hypot(a[0]-b2[0],a[1]-b2[1])-a[2]-b2[2]
            if g<6.0: n+=1
            mg=min(mg,g)
    # 本体
    for d,y in ci:
        for e,ey in cj:
            W1,L1=CH[d][1],CH[d][0]; W2,L2=CH[e][1],CH[e][0]
            ox=min(S['xs'][i]+W1/2,S['xs'][j]+W2/2)-max(S['xs'][i]-W1/2,S['xs'][j]-W2/2)
            oy=min(y+L1/2,ey+L2/2)-max(y-L1/2,ey-L2/2)
            if ox>0 and oy>0 and ox*oy>4: n+=100
    return n,round(mg,2)

ph=list(S['phases'])
# 先固定其它列相位，穷举 col5/col6
best=None
for p5 in [x/2 for x in range(200)]:
    for p6 in [x/2 for x in range(200)]:
        a,_=cnt_pair(5,6,p5,p6)
        b,_=cnt_pair(4,5,ph[4],p5)
        c,_=cnt_pair(6,7,p6,ph[7])
        tot=a+b+c
        if best is None or tot<best[0]:
            best=(tot,p5,p6,a,b,c)
            if tot==0: break
    if best[0]==0: break
print('best',best)
print('pair details',cnt_pair(5,6,best[1],best[2]),cnt_pair(4,5,ph[4],best[1]),cnt_pair(6,7,best[2],ph[7]))
json.dump({'xs':S['xs'],'bins':S['bins'],'phases':[ph[0],ph[1],ph[2],ph[3],ph[4],best[1],best[2],ph[7]]},
          open('tools/B08_batch/_work/b083_pair_tuned.json','w'))
