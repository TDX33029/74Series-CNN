#!/usr/bin/env python3
"""Generic 2D simulated annealing packer for B04-2 chips (rot=90).
Hard constraints from simulate.py:
  check1: constraint rects (w=2HW, h=L) must not overlap
  check2: pad rects (w=2HW, h=2VH) gap >= 6
  check4: pad rect within board [11.8,3925.2] x [-3216.2,-11.8]
  check5: pad rect gap >=6 to J and LED pad rects
Objective: minimize x-span + alignment deviation + strong-connection distance.
"""
import json, math, random, sys, collections
import numpy as np

BOARD = 'tools/b04_batch/data/B04-2_CONV1_board.json'
d = json.load(open(BOARD, encoding='utf-8'))
comps = {c['des']: c for c in d['comps']}
chips = [c['des'] for c in d['comps'] if c['des'].startswith('U')]
N = len(chips)

def pad_ext(c):
    xs=[];ys=[]
    for p in c['pins']:
        pa=p.get('pad') or []
        r=max(pa[1],pa[2])/2 if len(pa)>=3 else 31.5
        xs += [p['x']-r-c['x'], p['x']+r-c['x']]
        ys += [p['y']-r-c['y'], p['y']+r-c['y']]
    return max(max(xs),-min(xs)), max(max(ys),-min(ys))

def body_L(fp):
    import re
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp)
    return float(m.group(1))*1000/25.4

HW = {c: pad_ext(comps[c])[0] for c in chips}
VH = {c: pad_ext(comps[c])[1] for c in chips}
BL = {c: body_L(comps[c]['fp']) for c in chips}

# fixed J/LED pad rects
FIX = []
for c in d['comps']:
    if c['des'].startswith(('J','LED')):
        hx,hy = pad_ext(c)
        FIX.append((c['x']-hx, c['y']-hy, c['x']+hx, c['y']+hy))

# pin header net y
SKIP={'GND','VCC','+5V','+VLED','VLED','+3V3'}
j=next(c for c in d['comps'] if c['des'].startswith('J'))
net_y=collections.defaultdict(list)
for p in j['pins']:
    if p['net'] and p['net'].upper() not in SKIP: net_y[p['net']].append(p['y'])
net_y={n:sum(v)/len(v) for n,v in net_y.items()}
ideal={};npin={}
for c in chips:
    ns=set(p['net'] for p in comps[c]['pins'] if p['net'] in net_y)
    ideal[c]=sum(net_y[n] for n in ns)/len(ns) if ns else None
    npin[c]=len(ns)
# strong connections
uw=collections.Counter(); net2u=collections.defaultdict(set)
for c in chips:
    for p in comps[c]['pins']:
        if p['net'] and p['net'].upper() not in SKIP: net2u[p['net']].add(c)
for n,us in net2u.items():
    us=sorted(us)
    for a in range(len(us)):
        for b in range(a+1,len(us)): uw[(us[a],us[b])]+=1
STRONG=[(a,b,n) for (a,b),n in uw.items() if n>=4]

def rect_gap(a,b):
    dx=max(b[0]-a[2],a[0]-b[2],0)
    dy=max(b[1]-a[3],a[1]-b[3],0)
    return math.hypot(dx,dy)

def violations(x,y, detail=False):
    """return total violation amount (want 0)."""
    R=[];P=[]
    for i,c in enumerate(chips):
        hw,vh,bl=HW[c],VH[c],BL[c]
        R.append((x[i]-hw, y[i]-bl/2, x[i]+hw, y[i]+bl/2))
        P.append((x[i]-hw, y[i]-vh, x[i]+hw, y[i]+vh))
    v=0.0
    for i in range(N):
        for k in range(i+1,N):
            a,b=R[i],R[k]
            ox=min(a[2],b[2])-max(a[0],b[0]); oy=min(a[3],b[3])-max(a[1],b[1])
            if ox>0 and oy>0: v += ox*oy/100.0
            g=rect_gap(P[i],P[k])
            if g<6: v += (6-g)*5
    for i in range(N):
        a=P[i]
        if a[0]<11.8: v+=(11.8-a[0])*10
        if a[2]>3925.2: v+=(a[2]-3925.2)*10
        if a[1]<-3216.2: v+=(-3216.2-a[1])*10
        if a[3]>-11.8: v+=(a[3]+11.8)*10
        for f in FIX:
            g=rect_gap(a,f)
            if g<6: v+=(6-g)*5
    return v

def obj(x,y):
    # objective (lower better)
    xmin=min(x[i]-HW[c] for i,c in enumerate(chips))
    xmax=max(x[i]+HW[c] for i,c in enumerate(chips))
    span=xmax-xmin
    align=sum(abs(y[i]-ideal[c])*npin[c] for i,c in enumerate(chips) if ideal[c] is not None)
    wire=0.0
    for a,b,n in STRONG:
        ia,ib=chips.index(a),chips.index(b)
        wire+= (abs(x[ia]-x[ib])+abs(y[ia]-y[ib]))*n
    return span*1.0 + align*0.5 + wire*0.3

def run(iters=2000000, seed=1):
    random.seed(seed)
    # initial from current layout
    x=np.array([comps[c]['x'] for c in chips],float)
    y=np.array([comps[c]['y'] for c in chips],float)
    v=violations(x,y); o=obj(x,y)
    E = v*1000 + o
    bestE=E; bestx=x.copy(); besty=y.copy(); bestv=v
    T0=200.0; Tend=0.01
    for it in range(iters):
        T=T0*(Tend/T0)**(it/iters)
        i=random.randrange(N)
        ox,oy=x[i],y[i]
        if random.random()<0.5:
            x[i]+=random.gauss(0,60); y[i]+=random.gauss(0,120)
        else:
            # snap toward a column grid
            x[i]+=random.choice([-100,-50,50,100])
            y[i]+=random.choice([-200,-100,100,200])
        nv=violations(x,y)
        if nv==0:
            no=obj(x,y)
            nE=nv*1000+no
        else:
            no=0; nE=nv*1000+o
        if nE<E or random.random()<math.exp((E-nE)/T):
            E=nE; v=nv; o=no
            if E<bestE:
                bestE=E;bestx=x.copy();besty=y.copy();bestv=nv
        else:
            x[i],y[i]=ox,oy
        if it%100000==0:
            print(f'it={it} T={T:.2f} E={E:.1f} v={v:.1f} best_v={bestv:.1f} best_E={bestE:.1f}',flush=True)
    print('FINAL best violation:',bestv,'obj:',obj(bestx,besty))
    out={c:{'x':round(bestx[i],1),'y':round(besty[i],1),'rot':comps[c]['rot'],'layer':1} for i,c in enumerate(chips)}
    json.dump(out,open('tools/b04_batch/work/sa_layout.json','w',encoding='utf-8'),indent=1)
    print('wrote sa_layout.json')

if __name__=='__main__':
    run(iters=int(sys.argv[1]) if len(sys.argv)>1 else 500000, seed=int(sys.argv[2]) if len(sys.argv)>2 else 1)
