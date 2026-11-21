#!/usr/bin/env python3
"""Build B08-4 v3 layout: exact-pad-clearance 9-column solution."""
import json,re,sys
B=json.load(open('tools/B08_batch/data/B08-4_FC1_board.json',encoding='utf-8'))
BASE=json.load(open('tools/B08_batch/plans/B08-4_FC1/layout_v2_drc9_failed.json',encoding='utf-8'))
EDGE=11.8;Y0,Y1=-3228.3465,0.0
MARGIN=7.0
SHIFT=40.0   # Q/R/RP nudge right (LED clearance stays 12.3mil)

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
def padhw(pp,delta):
    pa=pp['pad'];w,h=pa[1],pa[2];prot=(abs(pp.get('rot',pp.get('rotation',0)) or 0)+delta)%180
    return (h/2,w/2) if prot%180==90 else (w/2,h/2)
comp={c['des']:c for c in B['comps']}
info={}
for des,c in comp.items():
    if not des.startswith('U'):continue
    E=max(abs(-(pp['y']-c['y']))+padhw(pp,90)[0] for pp in c['pins'])
    ey=max(abs(pp['x']-c['x'])+max(pp['pad'][1],pp['pad'][2])/2 for pp in c['pins'])
    L,W=fpLW(c['fp']);info[des]=(E,ey,L/2)

COLS=[
 ['U9013','U9133','U9010'],
 ['U9029','U9022','U9030','U9018'],
 ['U9114','U9113','U9084'],
 ['U9026','U9109','U9011','U9110'],
 ['U9001','U9008','U9007'],
 ['U9143','U9132','U9145','U9009'],
 ['U9035','U9036','U9025'],
 ['U9033','U9021','U9034','U9017'],
 ['U9142','U9006','U9004'],
]
allu=[d for c in COLS for d in c]
assert sorted(allu)==sorted(info) and len(allu)==31

def seps(col):
    return [max(info[col[i]][1]+info[col[i+1]][1]+8,info[col[i]][2]+info[col[i+1]][2]+1) for i in range(len(col)-1)]

Jright=176.5
XS=[Jright+MARGIN+max(info[d][0] for d in COLS[0])]
for i in range(1,9):
    E1=max(info[d][0] for d in COLS[i-1]);E2=max(info[d][0] for d in COLS[i])
    XS.append(XS[-1]+E1+E2+MARGIN)
print('XS', ['%.2f'%x for x in XS])
out={k:dict(v) for k,v in BASE.items() if not k.startswith('U')}
# nudge Q/R/RP right by SHIFT (LED untouched)
for k,v in out.items():
    if k.startswith(('Q','R')) and k!='LEDP1':
        v['x']=round(v['x']+SHIFT,2)
# y stacks
for i,col in enumerate(COLS):
    S=seps(col);stack=sum(S)
    hi=(Y1-EDGE-info[col[0]][1]);lo=(Y0+EDGE+info[col[-1]][1])+stack
    top=(hi+lo)/2
    offs=[0.0]
    for s in S:offs.append(offs[-1]-s)
    for k,d in enumerate(col):
        out[d]=dict(x=round(XS[i],2),y=round(top+offs[k],2),rot=90,layer=1)
    print('col%d x=%.1f'%(i,XS[i]),[(d,round(top+offs[k],1)) for k,d in enumerate(col)])
assert len(out)==113
f='tools/B08_batch/plans/B08-4_FC1/layout.json'
json.dump(out,open(f,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',f)
