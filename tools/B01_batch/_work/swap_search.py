#!/usr/bin/env python3
"""在合格 v1 方案基础上，尝试跨列交换以改善'高频连接靠左列'，严格保持所有硬约束。
只读 board.json + v1 layout.json；输出 layout.json（若找到改进）。"""
import json,re,collections,math,copy,sys
import numpy as np

BD=r'D:\Document\tempPrj\74Series-CNN\tools\B01_batch\data\B01_SUPERVISOR_board.json'
LY=r'D:\Document\tempPrj\74Series-CNN\tools\B01_batch\plans\B01_SUPERVISOR\layout.json'
d=json.load(open(BD,encoding='utf-8')); lay=json.load(open(LY,encoding='utf-8'))
comps={c['des']:c for c in d['comps']}
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
def norm(n):return (n or '').upper()
poly=next(o['polygon'] for o in d['outline'] if o.get('polygon') and o['polygon'][0]=='R')
BX0=float(poly[1]);BY1=float(poly[2]);BX1=BX0+float(poly[3]);BY0=BY1-float(poly[4])
TOP=-15.0;BOT=BY0+15.0
def fpL(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp);return float(m.group(1))*1000/25.4 if m else 800.0
def rp(p):
    a=p.get('pad') or [];return max(a[1],a[2])/2 if len(a)>=3 else 31.5
L={c['des']:fpL(c['fp']) for c in d['comps'] if c['des'].startswith('U')}
PAD={}
for c in d['comps']:
    if not c['des'].startswith('U'):continue
    PAD[c['des']]=np.array([[p['x']-c['x'],p['y']-c['y'],rp(p)] for p in c['pins']],float)
NET={c['des']:[p.get('net') or '' for p in c['pins']] for c in d['comps'] if c['des'].startswith('U')}
def vh(ds):
    a=PAD[ds];return float(np.max(np.abs(a[:,1])+a[:,2]))
def pgap(a,b):
    ea=vh(a)-L[a]/2;eb=vh(b)-L[b]/2
    return max(12.0,8.0+max(0,ea)+max(0,eb))
def place(order):
    n=len(order);Ls=[L[x] for x in order];vs=[vh(x) for x in order]
    gs=[pgap(order[i-1],order[i]) for i in range(1,n)] if n>1 else []
    s=1.0
    while True:
        eff=[g*s for g in gs]
        cs=sum(Ls)+sum(eff)-(Ls[0]+Ls[-1])/2
        if cs<=(TOP-BOT)-vs[0]-vs[-1]+1e-6:break
        s-=0.02
        if s<0:return None
    y={};cy=TOP-vs[0]
    for i,ds in enumerate(order):
        if i>0:cy-=(Ls[i-1]+Ls[i])/2+eff[i-1]
        y[ds]=cy
    for ds,yy in y.items():
        if yy+vh(ds)>TOP+1e-6 or yy-vh(ds)<BOT-1e-6:return None
    return y
# fixed pads layer1
fx=[];fr=[];fn=[]
for c in d['comps']:
    if c.get('layer')!=1 or c['des'].startswith('U'):continue
    for p in c['pins']:
        fx.append((p['x'],p['y']));fr.append(rp(p));fn.append(p.get('net') or '')
fx=np.array(fx);fr=np.array(fr);fn=np.array(fn)
CLEAR=6.5
def min_gap(pos):
    ds=list(pos);mind=1e9;nv=0
    for i in range(len(ds)):
        a=PAD[ds[i]]+np.array([pos[ds[i]][0],pos[ds[i]][1],0])
        an=np.array(NET[ds[i]])
        for k in range(i+1,len(ds)):
            b=PAD[ds[k]]+np.array([pos[ds[k]][0],pos[ds[k]][1],0])
            dd=np.sqrt(((a[:,None,:]-b[None,:,:])**2).sum(2));g=dd-a[:,None,2]-b[None,:,2]
            same=(an[:,None]==np.array(NET[ds[k]])[None,:])&(an[:,None]!='')
            g=np.where(same,np.inf,g)
            gm=float(g.min());mind=min(mind,gm);nv+=int((g<CLEAR).sum())
        dd=np.sqrt(((a[:,None,:2]-fx[None,:,:])**2).sum(2));g=dd-a[:,None,2]-fr[None,:]
        same=(an[:,None]==fn[None,:])&(an[:,None]!='')
        g=np.where(same,np.inf,g)
        gm=float(g.min());mind=min(mind,gm);nv+=int((g<CLEAR).sum())
    return mind,nv
# nets for wire_span
j=next(c for c in d['comps'] if c['des'].startswith('J'))
nety=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and norm(p['net']) not in SKIP:nety[p['net']].append(p['y'])
nety={n:sum(v)/len(v) for n,v in nety.items()}
ideal={};nJ={}
for c in d['comps']:
    if not c['des'].startswith('U'):continue
    ns=set(p['net'] for p in c['pins'] if p['net'] in nety)
    nJ[c['des']]=len(ns);ideal[c['des']]=sum(nety[n] for n in ns)/len(ns) if ns else None
net_u=collections.defaultdict(list)
for ds in PAD:
    for k,(dx,dy,r) in enumerate(PAD[ds]):
        nn=NET[ds][k]
        if nn and norm(nn) not in SKIP:net_u[nn].append((ds,dx,dy))
fix_net=collections.defaultdict(list)
for c in d['comps']:
    if c['des'].startswith('U'):continue
    for p in c['pins']:
        nn=p.get('net') or ''
        if nn and norm(nn) not in SKIP:fix_net[nn].append((p['x'],p['y']))
def metrics(pos):
    pd=sum(abs(pos[ds][1]-ideal[ds]) for ds in pos if ideal[ds] is not None)
    ws=0.0
    for nn,items in net_u.items():
        pts=[(pos[ds][0]+dx,pos[ds][1]+dy) for ds,dx,dy in items]+fix_net.get(nn,[])
        if len(pts)<2:continue
        xs=[p[0] for p in pts];ys=[p[1] for p in pts]
        ws+=(max(xs)-min(xs))+(max(ys)-min(ys))
    left=sum(nJ[ds]*COLIDX[round(pos[ds][0])] for ds in pos)
    return pd,ws,left
COLS=sorted(set(round(c['x']) for c in d['comps'] if c['des'].startswith('U')))
COLIDX={x:i for i,x in enumerate(COLS)}
FREE=[x for x in COLS if x<3100]
def evaluate(pos):
    mind,nv=min_gap(pos)
    if nv:return None
    pd,ws,left=metrics(pos)
    return pd*3+ws*0.15+left*40.0,pd,ws,left,mind
pos0={ds:(lay[ds]['x'],lay[ds]['y']) for ds in lay}
base=evaluate(pos0)
print('base',base)
bestpos=copy.deepcopy(pos0);bestev=base
# greedy swap search
for rnd in range(12):
    improved=False;bestcand=None;bestcev=None
    chips=list(pos0)
    for i in range(len(chips)):
        for k in range(i+1,len(chips)):
            a,b=chips[i],chips[k]
            xa,ya=bestpos[a];xb,yb=bestpos[b]
            if round(xa)==round(xb) or round(xa) not in FREE or round(xb) not in FREE:continue
            # membership after swap
            colmem=collections.defaultdict(list)
            for ds,(x,y) in bestpos.items():colmem[round(x)].append(ds)
            # swap membership
            ca,cb=round(xa),round(xb)
            colmem[ca]=[b if t==a else t for t in colmem[ca]]
            colmem[cb]=[a if t==b else t for t in colmem[cb]]
            # y from place, ordered by current y desc
            newy={ds:(x,y) for ds,(x,y) in bestpos.items()}
            oa=sorted(colmem[ca],key=lambda t:-bestpos[t][1])
            ob=sorted(colmem[cb],key=lambda t:-bestpos[t][1])
            ya2=place(oa);yb2=place(ob)
            if ya2 is None or yb2 is None:continue
            for ds in oa:newy[ds]=(xa,ya2[ds])
            for ds in ob:newy[ds]=(xb,yb2[ds])
            e=evaluate(newy)
            if e is None:continue
            if e[0]<bestev[0]-1:
                if bestcand is None or e[0]<bestcev[0]:bestcand,bestcev=newy,e
    if bestcand:
        bestpos,bestev=bestcand,bestcev;improved=True
        print(f'round{rnd} improved -> cost={bestev[0]:.0f} pd={bestev[1]:.0f} ws={bestev[2]:.0f} left={bestev[3]:.0f}')
    if not improved:break
print('FINAL',bestev)
# report swaps
for ds in sorted(pos0):
    o=pos0[ds];n=bestpos[ds]
    if abs(o[0]-n[0])>1 or abs(o[1]-n[1])>1:
        print(f'  {ds}: x{o[0]:.1f}->{n[0]:.1f} y{o[1]:.1f}->{n[1]:.1f}')
# write if improved
if bestev[0]<base[0]-1:
    for ds,(x,y) in bestpos.items():
        lay[ds]={'x':round(x,2),'y':round(y,2),'rot':comps[ds]['rot'],'layer':comps[ds]['layer']}
    json.dump(lay,open(LY,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('WROTE improved layout')
else:
    print('NO improvement, layout unchanged')
