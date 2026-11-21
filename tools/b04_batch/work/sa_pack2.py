#!/usr/bin/env python3
"""Vectorized 2D SA packer for B04-2 (rot=90), exact simulate.py constraints."""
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

FIX=[]
for c in d['comps']:
    if c['des'].startswith(('J','LED')):
        hx,hy=pad_ext(c); FIX.append((c['x']-hx,c['y']-hy,c['x']+hx,c['y']+hy))
FX=np.array(FIX)

I,J=np.triu_indices(N,1)
SUMHW=HW[I]+HW[J]
SUMVH=VH[I]+VH[J]
SUML=(BL[I]+BL[J])/2

def viol(x,y):
    # constraint-rect overlap
    ox=SUMHW-np.abs(x[I]-x[J])
    oy=SUML-np.abs(y[I]-y[J])
    area=np.where((ox>0)&(oy>0),ox*oy,0)
    v=area.sum()/100.0
    # pad gap (rect gap)
    dx=np.maximum(SUMHW-np.abs(x[I]-x[J]),0)
    dy=np.maximum(SUMVH-np.abs(y[I]-y[J]),0)
    g=np.hypot(dx,dy)
    v+=np.maximum(6-g,0).sum()*5
    # board
    pl=x-HW; pr=x+HW; pt=y+VH; pb=y-VH
    v+=np.maximum(11.8-pl,0).sum()*10
    v+=np.maximum(pr-3925.2,0).sum()*10
    v+=np.maximum(-3216.2-pb,0).sum()*10
    v+=np.maximum(pt+11.8,0).sum()*10
    # fixed
    for f in FX:
        fx0,fy0,fx1,fy1=f
        dxf=np.maximum(np.maximum(fx0-pr,pl-fx1),0)
        dyf=np.maximum(np.maximum(fy0-pt,pb-fy1),0)
        gf=np.hypot(dxf,dyf)
        v+=np.maximum(6-gf,0).sum()*5
    return v

SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
j=next(c for c in d['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and p['net'].upper() not in SKIP: net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
ideal=np.array([sum(net_y[p['net']] for p in comps[c]['pins'] if p['net'] in net_y)/max(1,len([p for p in comps[c]['pins'] if p['net'] in net_y])) for c in chips])
npin=np.array([len(set(p['net'] for p in comps[c]['pins'] if p['net'] in net_y)) for c in chips])
uw=collections.Counter(); n2u=collections.defaultdict(set)
for c in chips:
    for p in comps[c]['pins']:
        if p['net'] and p['net'].upper() not in SKIP: n2u[p['net']].add(c)
for n,us in n2u.items():
    us=sorted(us)
    for a0 in range(len(us)):
        for b0 in range(a0+1,len(us)): uw[(us[a0],us[b0])]+=1
STRONG=[(chips.index(a),chips.index(b),n) for (a,b),n in uw.items() if n>=4]
SA=np.array([s[0] for s in STRONG]); SB=np.array([s[1] for s in STRONG]); SN=np.array([s[2] for s in STRONG])

def obj(x,y):
    span=(x+HW).max()-(x-HW).min()
    align=(np.abs(y-ideal)*npin).sum()
    wire=(np.abs(x[SA]-x[SB])+np.abs(y[SA]-y[SB])).dot(SN)
    return span+align*0.5+wire*0.3

def run(iters,seed):
    random.seed(seed); np.random.seed(seed)
    x=np.array([comps[c]['x'] for c in chips],float)
    y=np.array([comps[c]['y'] for c in chips],float)
    v=viol(x,y); o=obj(x,y); E=v*2000+o
    bestE=E;bx=x.copy();by=y.copy();bv=v
    T0=300.0;Tend=0.005
    for it in range(iters):
        T=T0*(Tend/T0)**(it/iters)
        i=random.randrange(N); ox,oy=x[i],y[i]
        scale=max(1.0, T/50.0)
        if random.random()<0.6:
            x[i]+=random.gauss(0,40*scale); y[i]+=random.gauss(0,80*scale)
        else:
            x[i]+=random.choice([-150,-80,-40,40,80,150])*min(1,scale)
            y[i]+=random.choice([-200,-100,-50,50,100,200])*min(1,scale)
        nv=viol(x,y)
        if nv<1e-9:
            no=obj(x,y); nE=no
        else:
            no=o; nE=nv*2000+o
        if nE<E or random.random()<math.exp((E-nE)/T):
            E=nE;v=nv;o=no
            if E<bestE: bestE=E;bx=x.copy();by=y.copy();bv=nv
        else:
            x[i],y[i]=ox,oy
        if it%200000==0:
            print(f'it={it} T={T:.3f} v={v:.2f} bv={bv:.2f} E={E:.0f} bE={bestE:.0f}',flush=True)
    print('FINAL bv=',bv,'span=',(bx+HW).max()-(bx-HW).min(),'obj=',obj(bx,by))
    out={c:{'x':round(bx[i],1),'y':round(by[i],1),'rot':comps[c]['rot'],'layer':1} for i,c in enumerate(chips)}
    json.dump(out,open('tools/b04_batch/work/sa2_layout.json','w',encoding='utf-8'),indent=1)
    print('wrote sa2_layout.json')

if __name__=='__main__':
    run(int(sys.argv[1]) if len(sys.argv)>1 else 500000, int(sys.argv[2]) if len(sys.argv)>2 else 1)
