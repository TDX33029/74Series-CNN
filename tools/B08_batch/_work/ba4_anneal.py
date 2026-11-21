#!/usr/bin/env python3
"""Simulated annealing: per-chip x/y placement in 9 columns, exact pad conflict criterion."""
import json,random,math,sys,re
import numpy as np
random.seed(5)
B='tools/B08_batch/data/B08-4_FC1_board.json'
b=json.load(open(B,encoding='utf-8'))
cur=json.load(open('tools/B08_batch/plans/B08-4_FC1/layout.json',encoding='utf-8'))
EDGE=11.8;X0,Y0,X1,Y1=0.0,-3228.3465,3937.0079,0.0
MARGIN=float(sys.argv[1]) if len(sys.argv)>1 else 12.0

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
def padhw(pp):
    pa=pp['pad'];w,h=pa[1],pa[2];prot=abs(pp.get('rot',pp.get('rotation',0)) or 0)%180
    return (h/2,w/2) if prot==90 else (w/2,h/2)
comp={c['des']:c for c in b['comps'] if c.get('des')}
# U pad offsets relative center (rot90)
UP={}
for des,c in comp.items():
    if not des.startswith('U'):continue
    arr=[]
    for pp in c['pins']:
        hw,hh=padhw({'pad':pp['pad'],'rot':(pp.get('rot',0)+90)%180})
        arr.append((-(pp['y']-c['y']),pp['x']-c['x'],hw,hh,pp['net']))
    UP[des]=np.array([[a,bb,hw,hh] for a,bb,hw,hh,n in arr])
    L,W=fpLW(c['fp']); UP[des+'_bh']=L/2;UP[des+'_bw']=W/2
    UP[des+'_nets']=[n for *_,n in arr]
U=list(k for k in UP if not k.endswith(('_bh','_bw','_nets')))
# fixed pads layer1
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
    elif d in cur and cur[d].get('layer')==1 and not d.startswith('U'):fixed.extend(xfpad(c,cur[d]))
smd=[]
for c in b['comps']:
    if c['des'] in cur and cur[c['des']].get('layer')==2:
        smd.extend(xfpad(c,cur[c['des']]))

# group by current x column
from collections import defaultdict
col=defaultdict(list)
for d in U:col[round(cur[d]['x'])].append(d)
cols=sorted(col)
print('columns',cols)
X0s={cx:cur[next(iter(v))]['x'] for cx,v in col.items()}

def conflicts(pos,margin=MARGIN):
    """count pad pairs with xoverlap and yoverlap beyond margin; pos dict des->(x,y)"""
    pts=[];net=[]
    for d,(x,y) in pos.items():
        a=UP[d]
        pts.append(np.column_stack([a[:,0]+x,a[:,1]+y,a[:,2],a[:,3]]))
        net.extend(UP[d+'_nets'])
    # add fixed
    for f in fixed:
        pts.append(np.array([[f[0],f[1],f[2],f[3]]]));net.append(f[4])
    P=np.vstack(pts); NN=np.array(net)
    N=len(P)
    # blockwise to save memory? 31*~18=560 pads -> 300k pairs ok
    dx=np.abs(P[:,0,None]-P[None,:,0])
    dy=np.abs(P[:,1,None]-P[None,:,1])
    xth=P[:,2,None]+P[None,:,2]+margin
    yth=P[:,3,None]+P[None,:,3]+margin
    same=(NN[:,None]==NN[None,:]) & (NN[:,None]!='')
    mask=(dx<xth)&(dy<yth)&(~same)
    # exclude same-component pairs: need des index
    # build des index
    return mask

# simpler: use des index array
def score(pos,margin=MARGIN):
    pts=[];net=[];own=[]
    for i,(d,(x,y)) in enumerate(pos.items()):
        a=UP[d]
        pts.append(np.column_stack([a[:,0]+x,a[:,1]+y,a[:,2],a[:,3]]))
        net.extend(UP[d+'_nets']);own.extend([i]*len(a))
    for f in fixed:
        pts.append(np.array([[f[0],f[1],f[2],f[3]]]));net.append(f[4]);own.extend([-1000-len(own)]*1)
    P=np.vstack(pts);NN=np.array(net);OWN=np.array(own)
    dx=np.abs(P[:,0,None]-P[None,:,0]);dy=np.abs(P[:,1,None]-P[None,:,1])
    xth=P[:,2,None]+P[None,:,2]+margin;yth=P[:,3,None]+P[None,:,3]+margin
    same=(NN[:,None]==NN[None,:])&(NN[:,None]!='')
    surv=(OWN[:,None]!=OWN[None,:])&(~same)&(dx<xth)&(dy<yth)
    n=int(surv.sum())
    # severity: min margin violation
    viol=np.where(surv,(xth-dx)+(yth-dy),0)
    return n,float(viol.max()) if n else 0

# initial positions
pos={d:(cur[d]['x'],cur[d]['y']) for d in U}
print('initial conflicts margin',MARGIN,score(pos)[:1],score(pos)[1])
best=score(pos)[0];bestpos=dict(pos)
# SA: move chips in x +/- and y in increments of 50
T=5.0
for it in range(30000):
    d=random.choice(U)
    ox,oy=pos[d]
    nx=ox+random.choice([-12,-8,-4,0,4,8,12])
    ny=oy+random.choice([-50,-25,0,25,50])
    # bounds
    a=UP[d]
    if nx+a[:,0].min()-EDGE<X0 or nx+a[:,0].max()+EDGE>X1:continue
    if ny+a[:,1].min()-EDGE<Y0 or ny+a[:,1].max()+EDGE>Y1:continue
    pos[d]=(nx,ny)
    s=score(pos)[0]
    if s<=best or random.random()<math.exp(-(s-best)/max(T,0.01)):
        if s<best:best=s;bestpos=dict(pos)
    else:
        pos[d]=(ox,oy)
    T*=0.9999
print('best conflicts',best)
# report per-chip x
for cx in cols:
    print(cx,[(d,round(bestpos[d][0],1),round(bestpos[d][1],1)) for d in col[cx]])
json.dump({d:dict(x=round(bestpos[d][0],2),y=round(bestpos[d][1],2),rot=90,layer=1) for d in U},
          open('tools/B08_batch/_work/ba4_anneal_u.json','w',encoding='utf-8'),ensure_ascii=False)
