#!/usr/bin/env python3
"""Solve B08-4 U layout with exact axis-aligned pad-shape clearance (12mil target)."""
import json,random,math,sys,re
import numpy as np

BOARD='tools/B08_batch/data/B08-4_FC1_board.json'
V1='tools/B08_batch/plans/B08-4_FC1/layout_v1_failed.json'
b=json.load(open(BOARD,encoding='utf-8'))
v1=json.load(open(V1,encoding='utf-8'))
stageB={k:v for k,v in v1.items() if not k.startswith('U')}
EDGE=11.8; X0,Y0,X1,Y1=0.0,-3228.3465,3937.0079,0.0
MARGIN=float(sys.argv[1]) if len(sys.argv)>1 else 12.0

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
def padhw(pp):
    pa=pp['pad'];w,h=pa[1],pa[2];prot=abs(pp.get('rot',pp.get('rotation',0)) or 0)%180
    if prot==90:return h/2,w/2
    return w/2,h/2

chips={}
for c in b['comps']:
    if not c['des'].startswith('U'):continue
    L,W=fpLW(c['fp']);cx,cy=c['x'],c['y']
    pads=[]
    for pp in c['pins']:
        dx,dy=pp['x']-cx,pp['y']-cy
        hw,hh=padhw({'pad':pp['pad'],'rot':(pp.get('rot',0)+90)%180})
        pads.append((-dy,dx,hw,hh,pp['net'],pp['n']))
    E=max(abs(a)+hw for a,bb,hw,hh,n,nn in pads)
    ey=max(abs(bb)+hh for a,bb,hw,hh,n,nn in pads)
    chips[c['des']]=dict(E=E,ey=ey,bh=L/2,pads=pads,L=L,fp=c['fp'])

def xfpad(c,v):
    cx,cy=c['x'],c['y'];delta=v.get('rot',c['rot'])-c['rot']
    out=[]
    for pp in c['pins']:
        dx0,dy0=pp['x']-cx,pp['y']-cy;t=math.radians(-delta)
        rx=dx0*math.cos(t)+dy0*math.sin(t);ry=-dx0*math.sin(t)+dy0*math.cos(t)
        hw,hh=padhw({'pad':pp['pad'],'rot':(pp.get('rot',0)+delta)%180})
        out.append((v['x']+rx,v['y']+ry,hw,hh,pp['net']))
    return out

fixed=[]
for c in b['comps']:
    d=c['des']
    if d.startswith('J'):fixed.extend(xfpad(c,{'x':c['x'],'y':c['y'],'rot':c['rot']}))
    elif d in stageB and stageB[d].get('layer')==1:fixed.extend(xfpad(c,stageB[d]))
smd=[]
for c in b['comps']:
    if c['des'] in stageB and stageB[c['des']].get('layer')==2:
        smd.extend(xfpad(c,stageB[c['des']]))

# per-chip max x-extent E computed above; column gap requirement uses max E of each column
# y stack: min spacing per pair = max(ey_i+ey_j+8, bh_i+bh_j+1)
def sepc(a,bb):
    A,B=chips[a],chips[bb]
    return max(A['ey']+B['ey']+8,A['bh']+B['bh']+1)

def fits(col):
    seps=[sepc(col[i],col[i+1]) for i in range(len(col)-1)]
    stack=sum(seps)
    cap=(Y1-EDGE-chips[col[0]]['ey'])-(Y0+EDGE+chips[col[-1]]['ey'])
    return stack<=cap,seps

# optimize assignment: minimize span = E0+E8+2*sum(E1..E7)+8*MARGIN
D=list(chips)
sizes=[3,4,3,4,3,4,3,4,3]
bestv=1e9;bestcols=None
random.seed(1)
for restart in range(20000):
    cols=[[] for _ in range(9)]
    cap=list(sizes)
    od=list(D);random.shuffle(od)
    for des in od:
        choices=[i for i in range(9) if cap[i]>0]
        ci=random.choice(choices)
        cols[ci].append(des);cap[ci]-=1
    if not all(fits(c)[0] for c in cols):continue
    Emax=[max(chips[x]['E'] for x in c) for c in cols]
    v=Emax[0]+Emax[-1]+2*sum(Emax[1:-1])+8*MARGIN
    if v<bestv:bestv=v;bestcols=[list(c) for c in cols]
if not bestcols:
    print('NO FEASIBLE ASSIGNMENT with margin',MARGIN);sys.exit(2)
print('best span %.1f margin %.1f'%(bestv,MARGIN))
for i,c in enumerate(bestcols):
    print(' col%d Emax=%.2f'%(i,max(chips[x]['E'] for x in c)),c)

# place columns: leftmost center so left pad edge >= J right edge + margin
Jright=max(f[0]+f[2] for f in fixed if f[4] and any(True for _ in [0]))
# simpler: J pads only
Jpads=[f for f in fixed if False]
Jright=176.5
leftE=max(chips[x]['E'] for x in bestcols[0])
Xs=[Jright+MARGIN+leftE]
for i in range(1,9):
    Eprev=max(chips[x]['E'] for x in bestcols[i-1])
    Ecur=max(chips[x]['E'] for x in bestcols[i])
    Xs.append(Xs[-1]+Eprev+Ecur+MARGIN)
print('Xs=',['%.1f'%x for x in Xs])
print('rightmost pad edge=%.1f'%(Xs[-1]+max(chips[x]['E'] for x in bestcols[-1])))
# check right vs Q/R
Qleft=min(f[0]-f[2] for f in smd)
print('SMD leftmost edge=%.1f'%Qleft,'gap=%.1f'%(Qleft-(Xs[-1]+max(chips[x]['E'] for x in bestcols[-1]))))

# y positions: center each column stack
Ypos=[]
for c in bestcols:
    ok,seps=fits(c)
    stack=sum(seps)
    hi=(Y1-EDGE-chips[c[0]]['ey'])
    lo=(Y0+EDGE+chips[c[-1]]['ey'])+stack
    top=(hi+lo)/2
    offs=[0.0]
    for s in seps:offs.append(offs[-1]-s)
    Ypos.append([top+o for o in offs])

# build layout
out={k:dict(v) for k,v in v1.items() if not k.startswith('U')}
for i,c in enumerate(bestcols):
    for k,d in enumerate(c):
        out[d]=dict(x=round(Xs[i],2),y=round(Ypos[i][k],2),rot=90,layer=1)
json.dump(out,open('tools/B08_batch/_work/ba4_drc_result.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('saved result',len(out))
