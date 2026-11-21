#!/usr/bin/env python3
"""Simulated annealing relayout for B04-3_CONV1 (offline only).
Hard constraints: simulate.py 5 checks. Soft: pin-header alignment / strong links / left bias.
Usage: python -I sa.py <out.json> [iters] [seed]
"""
import sys, json, copy, random, math, time
sys.path.insert(0,'tools/b04_batch/b04_3_work')
from geom import *

OUTF=sys.argv[1] if len(sys.argv)>1 else 'tools/b04_batch/b04_3_work/sa_out.json'
ITERS=int(sys.argv[2]) if len(sys.argv)>2 else 600000
SEED=int(sys.argv[3]) if len(sys.argv)>3 else 20261121
random.seed(SEED)

N=len(CHIPS)
IDX={d:i for i,d in enumerate(CHIPS)}

# initial state: reference coords, but rotate the two bottom chips to 90
x0=[COMPS[d]['x'] for d in CHIPS]
y0=[COMPS[d]['y'] for d in CHIPS]
r0=[90 if d in ('U7073','U7098') else COMPS[d]['rot'] for d in CHIPS]

def state2lay(s):
    return {CHIPS[i]:{'x':s['x'][i],'y':s['y'][i],'rot':s['r'][i],'layer':1} for i in range(N)}

def fast_viol(s):
    """Compute violations + smooth penalty using precomputed spans, no dict alloc."""
    xs=s['x'];ys=s['y'];rs=s['r']
    R=[];P=[];B=[]
    for i in range(N):
        pw,ph,bl,bw,sw,sh=SPAN[CHIPS[i]]
        if rs[i]==90:
            cw,ch=pw,max(ph,bl or 0); bwh,bhh=bw,bl; pwh,phh=pw,ph
        else:
            cw,ch=max(ph,bl or 0),pw; bwh,bhh=bl,bw; pwh,phh=ph,pw
        R.append((xs[i]-cw/2,ys[i]-ch/2,xs[i]+cw/2,ys[i]+ch/2))
        P.append((xs[i]-pwh/2,ys[i]-phh/2,xs[i]+pwh/2,ys[i]+phh/2))
        B.append((xs[i]-bwh/2,ys[i]-bhh/2,xs[i]+bwh/2,ys[i]+bhh/2))
    pen=0.0; c=[0,0,0,0,0]
    for i in range(N):
        for j in range(i+1,N):
            a=R[i];b=R[j]
            ox=min(a[2],b[2])-max(a[0],b[0]);oy=min(a[3],b[3])-max(a[1],b[1])
            if ox>0 and oy>0:
                ar=ox*oy;c[0]+=1;pen+=ar*3.0
            a=P[i];b=P[j]
            dx=max(b[0]-a[2],a[0]-b[2],0);dy=max(b[1]-a[3],a[1]-b[3],0)
            g=(dx*dx+dy*dy)**0.5
            if g<8:
                if g<6:c[1]+=1
                pen+=(8-g)**2*6
            a=B[i];b=B[j]
            ox=min(a[2],b[2])-max(a[0],b[0]);oy=min(a[3],b[3])-max(a[1],b[1])
            if ox>0 and oy>0:
                ar=ox*oy;c[2]+=1;pen+=ar*4.0
    for i in range(N):
        a=P[i]
        if a[0]<11.8 or a[2]>3925.2 or a[1]<-3216.2 or a[3]>-11.8:
            c[3]+=1
        pen+=max(0,11.8-a[0])**2*20+max(0,a[2]-3925.2)**2*20
        pen+=max(0,a[1]+3216.2)**2*20+max(0,a[3]+11.8)**2*20
        for fa in FIXED_RECT.values():
            dx=max(fa[0]-a[2],a[0]-fa[2],0);dy=max(fa[1]-a[3],a[1]-fa[3],0)
            g=(dx*dx+dy*dy)**0.5
            if g<8:
                if g<6:c[4]+=1
                pen+=(8-g)**2*6
    return c,pen

# soft objective: alignment (weighted), strong links, left bias for pin-rich chips
def soft(s):
    xs=s['x'];ys=s['y']
    cost=0.0
    for i,d in enumerate(CHIPS):
        if IDEAL[d] is not None:
            cost+=abs(ys[i]-IDEAL[d])*NPIN[d]*5.0
        cost+=NPIN[d]*xs[i]*0.35
    for a,b,n in STRONG:
        ia,ib=IDX[a],IDX[b]
        cost+=(abs(xs[ia]-xs[ib])+abs(ys[ia]-ys[ib]))*n*3.0
    return cost

def total(s, wpen=1.0):
    c,p=fast_viol(s)
    return p*wpen + soft(s), c, p

s={'x':list(x0),'y':list(y0),'r':list(r0)}
cur,cc,cp=total(s)
best=copy.deepcopy(s); bestc=cur; bestcnt=cc; bestpen=cp
print('init: pen=%.0f cnt=%s soft=%.0f'%(cp,cc,soft(s)),flush=True)

acc=0; start=time.time()
T0=2e7; T1=2e3
for it in range(ITERS):
    T=T0*(T1/T0)**(it/ITERS)
    op=random.random()
    old=copy.deepcopy(s)
    if op<0.55:
        i=random.randrange(N)
        sx=(200*(T/T0)**0.5+8); sy=(200*(T/T0)**0.5+8)
        s['x'][i]+=random.gauss(0,sx); s['y'][i]+=random.gauss(0,sy)
        s['x'][i]=max(300,min(3700,s['x'][i])); s['y'][i]=max(-3150,min(-250,s['y'][i]))
    elif op<0.70:
        i=random.randrange(N)
        s['x'][i]=random.uniform(300,3700); s['y'][i]=random.uniform(-3150,-250)
    elif op<0.88:
        i,j=random.sample(range(N),2)
        s['x'][i],s['x'][j]=s['x'][j],s['x'][i]
        s['y'][i],s['y'][j]=s['y'][j],s['y'][i]
        s['r'][i],s['r'][j]=s['r'][j],s['r'][i]
    elif op<0.96:
        i=random.randrange(N); base=s['x'][i]
        idx=[k for k in range(N) if abs(s['x'][k]-base)<60]
        dx=random.gauss(0,60*(T/T0)**0.5+5)
        for k in idx: s['x'][k]=max(300,min(3700,s['x'][k]+dx))
    else:
        # rot flip for fat chips
        d=random.choice(['U7073','U7098']); i=IDX[d]
        s['r'][i]=90 if s['r'][i]!=90 else 0
    nt,nc,np_=total(s)
    dn=nt-cur
    if dn<0 or random.random()<math.exp(-dn/T):
        cur,cc,cp=nt,nc,np_; acc+=1
        if cp<bestpen or (cp==bestpen and cur<bestc):
            best=copy.deepcopy(s);bestc=cur;bestcnt=cc;bestpen=cp
            if cp==0:
                pass
    else:
        s=old
    if it%100000==0:
        print(f'it={it} T={T:.0f} pen={cp:.0f} cnt={cc} soft={soft(s):.0f} bestpen={bestpen:.0f} acc={acc}',flush=True)

print(f'\nDONE iters={ITERS} time={time.time()-start:.1f}s acc={acc}')
print('BEST pen=%.1f cnt=%s soft=%.0f'%(bestpen,bestcnt,soft(best)))
lay=state2lay(best)
v=violations(lay,detail=True)
print('verify:',{k:v[k] for k in ['c1','c2','c3','c4','c5']})
json.dump(lay,open(OUTF,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('wrote',OUTF)
