#!/usr/bin/env python3
"""Fast vectorized SA packer for B04-2, rot=90 only.
Uses conservative x-range [182.5,3763.45] for J/LED clearance (J spans full height,
LED spans most of it); exact pairwise simulate.py constraints otherwise.
"""
import json, math, random, sys, collections, re
import numpy as np

BOARD='tools/b04_batch/data/B04-2_CONV1_board.json'
d=json.load(open(BOARD,encoding='utf-8'))
comps={c['des']:c for c in d['comps']}
chips=[c['des'] for c in d['comps'] if c['des'].startswith('U')]
N=len(chips)

def pad_ext(c):
    xs=[];ys=[]
    for p in c['pins']:
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        xs += [p['x']-r-c['x'], p['x']+r-c['x']]
        ys += [p['y']-r-c['y'], p['y']+r-c['y']]
    return max(max(xs),-min(xs)), max(max(ys),-min(ys))
HW=np.array([pad_ext(comps[c])[0] for c in chips])
VH=np.array([pad_ext(comps[c])[1] for c in chips])
BL=np.array([float(re.search(r'L([\d.]+)',comps[c]['fp']).group(1))*1000/25.4 for c in chips])
I,J=np.triu_indices(N,1)
SH=HW[I]+HW[J]; SV=VH[I]+VH[J]; SL=(BL[I]+BL[J])/2

def viol(x,y):
    ox=SH-np.abs(x[I]-x[J]); oy=SL-np.abs(y[I]-y[J])
    v=np.where((ox>0)&(oy>0),ox*oy,0).sum()/100.0
    dx=np.maximum(SH-np.abs(x[I]-x[J]),0); dy=np.maximum(SV-np.abs(y[I]-y[J]),0)
    v+=np.maximum(6-np.hypot(dx,dy),0).sum()*5
    pl=x-HW; pr=x+HW; pt=y+VH; pb=y-VH
    v+=np.maximum(182.5-pl,0).sum()*10 + np.maximum(pr-3763.45,0).sum()*10
    v+=np.maximum(-3216.2-pb,0).sum()*10 + np.maximum(pt+11.8,0).sum()*10
    return v

SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
j=next(c for c in d['comps'] if c['des'].startswith('J'))
ny=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and p['net'].upper() not in SKIP: ny[p['net']].append(p['y'])
ny={n:sum(v)/len(v) for n,v in ny.items()}
ideal=np.array([np.mean([ny[p['net']] for p in comps[c]['pins'] if p['net'] in ny] or [0]) for c in chips])
npin=np.array([len(set(p['net'] for p in comps[c]['pins'] if p['net'] in ny)) for c in chips])
uw=collections.Counter(); n2u=collections.defaultdict(set)
for c in chips:
    for p in comps[c]['pins']:
        if p['net'] and p['net'].upper() not in SKIP: n2u[p['net']].add(c)
for n,us in n2u.items():
    us=sorted(us)
    for a0 in range(len(us)):
        for b0 in range(a0+1,len(us)): uw[(us[a0],us[b0])]+=1
ST=[(chips.index(a),chips.index(b),n) for (a,b),n in uw.items() if n>=4]
SA=np.array([s[0] for s in ST]); SB=np.array([s[1] for s in ST]); SN=np.array([s[2] for s in ST])

def obj(x,y):
    span=(x+HW).max()-(x-HW).min()
    align=(np.abs(y-ideal)*npin).sum()
    wire=(np.abs(x[SA]-x[SB])+np.abs(y[SA]-y[SB])).dot(SN)
    return span+align*0.5+wire*0.3

def run(iters,seed):
    random.seed(seed);np.random.seed(seed)
    x=np.array([comps[c]['x'] for c in chips],float)
    y=np.array([comps[c]['y'] for c in chips],float)
    v=viol(x,y);o=obj(x,y);E=v*1000+o
    bE=E;bx=x.copy();by=y.copy();bv=v
    T0=100.0;Tend=0.001
    for it in range(iters):
        T=T0*(Tend/T0)**(it/iters)
        i=random.randrange(N);ox,oy=x[i],y[i]
        sc=max(0.05,T/20.0)
        if random.random()<0.7:
            x[i]+=random.gauss(0,50*sc);y[i]+=random.gauss(0,100*sc)
        else:
            x[i]+=random.choice([-120,-60,60,120])*min(1,sc)
            y[i]+=random.choice([-300,-150,150,300])*min(1,sc)
        nv=viol(x,y)
        if nv<1e-9: no=obj(x,y);nE=no
        else: no=o;nE=nv*1000+o
        if nE<E or random.random()<math.exp((E-nE)/T):
            E=nE;v=nv;o=no
            if E<bE:bE=E;bx=x.copy();by=y.copy();bv=nv
        else: x[i],y[i]=ox,oy
        if it%250000==0:print(f'it={it} T={T:.3f} v={v:.2f} bv={bv:.2f} bE={bE:.0f}',flush=True)
    print('FINAL bv=',bv,'span=',(bx+HW).max()-(bx-HW).min(),'obj=',obj(bx,by))
    out={c:{'x':round(bx[i],1),'y':round(by[i],1),'rot':comps[c]['rot'],'layer':1} for i,c in enumerate(chips)}
    json.dump(out,open('tools/b04_batch/work/sa3_layout.json','w',encoding='utf-8'),indent=1)
    print('wrote sa3_layout.json')

if __name__=='__main__':
    run(int(sys.argv[1]) if len(sys.argv)>1 else 1000000,int(sys.argv[2]) if len(sys.argv)>2 else 1)
