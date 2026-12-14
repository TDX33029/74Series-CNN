import sys; sys.path.insert(0,'.work_subA_v41')
from base import *
import collections,json
def chx(c):
    if c<0: return 100.0
    if c>=25: return XC[CONNS[25]]+100+250
    return XC[CONNS[c]]+100+186
spans={k:(min(chx(t['ch']) for t in v),max(chx(t['ch']) for t in v)) for k,v in NETS.items()}
keys=list(NETS)
la={k:spans[k][0] for k in keys}; ra={k:spans[k][1] for k in keys}
def partial(a,b):
    if ra[a]<=la[b]+1e-9 or ra[b]<=la[a]+1e-9: return False
    if (la[a]<=la[b] and ra[b]<=ra[a]) or (la[b]<=la[a] and ra[a]<=ra[b]): return False
    return True
adj={k:set() for k in keys}
for i in range(len(keys)):
    for j in range(i+1,len(keys)):
        if partial(keys[i],keys[j]): adj[keys[i]].add(keys[j]); adj[keys[j]].add(keys[i])
color={}; uncol=set(keys)
while uncol:
    best=None;bs=(-1,-1)
    for k in uncol:
        sat=len({color[n] for n in adj[k] if n in color})
        sc=(sat,len(adj[k]))
        if sc>bs: bs=sc;best=k
    used={color[n] for n in adj[best] if n in color}
    c=0
    while c in used: c+=1
    color[best]=c; uncol.discard(best)
# channel pad columns
def cols(c):
    if c<0: return None, XC[CONNS[0]]           # only right wall pad col
    if c>=25: return XC[CONNS[25]]+100, None    # only left wall
    return XC[CONNS[c]]+100, XC[CONNS[c+1]]
# assign u per (net,padidx)
PITCH=24.0
U={}
for c in range(-1,26):
    lc,rc=cols(c)
    for wall in ('L','R'):
        lst=[]
        for k,v in NETS.items():
            for i,t in enumerate(v):
                if t['ch']==c and t['wall']==wall: lst.append((color[k],t['row'],k,i))
        lst.sort()
        for L in range(6):
            sub=[x for x in lst if x[0]==L]
            for n,(L2,row,k,i) in enumerate(sub):
                if wall=='L': x_t=lc+50+PITCH*n
                else: x_t=rc-50-PITCH*n
                U[(k,i)]=x_t
print('u ranges ok; ch -1 count',len([1 for k,v in NETS.items() for i,t in enumerate(v) if t['ch']==-1]))
# REQ
REQ={}
for k,v in NETS.items():
    chs=[t['ch'] for t in v]
    lo,hi=min(chs),max(chs)
    rr=0
    if lo==hi:
        c=lo; lc,rc=cols(c)
        xs=sorted(U[(k,i)] for i in range(len(v)))
        Dl = (lc is not None) and (xs[0]-lc) or 0
        Dr = (rc is not None) and (rc-xs[-1]) or 0
        D=max(Dl,Dr)
        REQ[k]=D+57.3+12
        continue
    for i,t in enumerate(v):
        c=t['ch']; x_t=U[(k,i)]; lc,rc=cols(c)
        left_pads = lc is not None and x_t>lc+1
        right_pads= rc is not None and x_t<rc-1
        if c==lo: dirs=[1]
        elif c==hi: dirs=[-1]
        else: dirs=[1,-1]
        Ds=[]
        for d in dirs:
            if d>0 and left_pads: Ds.append(x_t-lc)
            elif d<0 and right_pads: Ds.append(rc-x_t)
        D=min(Ds) if Ds else 0.0
        rr=max(rr,D+57.3+12)
    REQ[k]=rr
print('REQ min %.0f max %.0f avg %.0f'%(min(REQ.values()),max(REQ.values()),sum(REQ.values())/len(REQ)))
print('REQ hist',sorted(collections.Counter(int(REQ[k]//50*50) for k in keys).items()))
# per layer lanes
tot=0
for L in range(6):
    ks=[k for k in keys if color[k]==L]
    parent={}
    for k in ks:
        cont=[n for n in ks if n!=k and la[n]<=la[k] and ra[k]<=ra[n] and (la[n]<la[k] or ra[n]>ra[k])]
        if cont: parent[k]=min(cont,key=lambda n:(ra[n]-la[n]))
    children=collections.defaultdict(list)
    for k,p in parent.items(): children[p].append(k)
    lane={}
    def getlane(k):
        if k in lane: return lane[k]
        lane[k]=0  # guard
        cl=[getlane(c) for c in children[k]]
        base=max([REQ[k]]+[x+12 for x in cl]) if cl else REQ[k]
        lane[k]=base
        return base
    for k in sorted(ks,key=lambda k:-(ra[k]-la[k])): getlane(k)
    mx=max(lane.values()) if lane else 0
    depth=max((len([1 for n in ks if n!=k and la[n]<=la[k] and ra[k]<=ra[n] and (la[n]<la[k] or ra[n]>ra[k])]) for k in ks),default=0)
    print('L%d n=%3d depth=%2d maxlane=%4.0f'%(L,len(ks),depth,mx))
    tot+=len(ks)
print('total',tot)
