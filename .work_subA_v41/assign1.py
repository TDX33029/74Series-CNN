import sys; sys.path.insert(0,'.work_subA_v41')
from base import *
import collections,json
# ---- coloring (DSATUR) ----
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
# ---- per channel/wall/layer ordering: u values ----
# u = x_t - x_leftpad. left wall: u=e>=40.5 increasing with row; right wall: u=W-e' decreasing with row
def chanW(c):
    if c<0: return XC[CONNS[0]]-12.0
    if c>=25: return 12598.4252-(XC[CONNS[25]]+100)
    return XC[CONNS[c+1]]-(XC[CONNS[c]]+100)
U={}  # (net, idx)->u
PITCH=24.0
for c in range(-1,26):
    W=chanW(c)
    for wall in ('L','R'):
        # collect (layer,row,net,idx)
        lst=[]
        for k,v in NETS.items():
            for i,t in enumerate(v):
                if t['ch']==c and t['wall']==wall: lst.append((color[k],t['row'],k,i))
        lst.sort()
        for L in range(6):
            sub=[x for x in lst if x[0]==L]
            for n,(L2,row,k,i) in enumerate(sub):
                if wall=='L': u=50+PITCH*n
                else: u=W-50-PITCH*n
                U[(k,i)]=u
# ---- lane requirement estimates ----
def reqs():
    out={}
    for k,v in NETS.items():
        rr=0
        # direction: pad index i run goes right if there are pads with larger channel; if same channel (local) etc
        for i,t in enumerate(v):
            c=t['ch']; u=U[(k,i)]; W=chanW(c)
            # run direction at this trunk
            chs=[t2['ch'] for t2 in v]
            # determine left/right extent: if this is the leftmost pad -> +x, rightmost -> -x, middle -> both directions minimized
            lo=min(chs); hi=max(chs)
            if c==lo and c<hi: dirs=[+1]
            elif c==hi and c>lo: dirs=[-1]
            elif lo==hi: dirs=None  # local: handled pairwise
            else: dirs=[+1,-1]
            if dirs is None: continue
            D=min(u if d>0 else W-u for d in dirs)
            hf=D+57.3
            rr=max(rr,hf+12)
        out[k]=rr
    return out
# local nets: two pads same channel; dirs: left pad +x, right pad -x
def local_req(k):
    v=NETS[k]; c=v[0]['ch']; W=chanW(c)
    # sort by u
    us=sorted(U[(k,i)] for i in range(len(v)))
    D=max(us[0], W-us[-1])
    return D+57.3+12
REQ={}
for k,v in NETS.items():
    chs=set(t['ch'] for t in v)
    if len(chs)==1: REQ[k]=local_req(k)
    else: REQ[k]=reqs()[k]
print('REQ stats', min(REQ.values()),max(REQ.values()), sum(REQ.values())/len(REQ))
print('REQ hist',collections.Counter(int(REQ[k]//50*50) for k in keys))
# ---- per layer lane assignment: laminar forest bottom-up ----
def layers_info():
    allok=True
    for L in range(6):
        ks=[k for k in keys if color[k]==L]
        # children: nets directly contained (choose parent = smallest container)
        parent={}
        for k in ks:
            cont=[n for n in ks if n!=k and la[n]<=la[k] and ra[k]<=ra[n] and (la[n]<la[k] or ra[n]>ra[k])]
            if cont:
                parent[k]=min(cont,key=lambda n:(ra[n]-la[n]))
        children=collections.defaultdict(list)
        for k,p in parent.items(): children[p].append(k)
        lane={}
        order=sorted(ks,key=lambda k:-(ra[k]-la[k]))  # outer first
        def getlane(k):
            if k in lane: return lane[k]
            cl=[getlane(c) for c in children[k]]
            base=max([REQ[k]]+[x+12 for x in cl]) if cl else REQ[k]
            lane[k]=base
            return base
        for k in order: getlane(k)
        mx=max(lane.values()) if lane else 0
        print('L%d n=%d depth=%d maxlane=%.0f'%(L,len(ks),max((len([1 for n in ks if n!=k and la[n]<=la[k] and ra[k]<=ra[n] and (la[n]<la[k] or ra[n]>ra[k])]) for k in ks),default=0),mx))
        if mx>652: allok=False
    return allok
layers_info()
