import sys,json,collections,math,random
sys.path.insert(0,'.work_subA_v41')
from base import *

# ---------- geometry constants ----------
PITCH=24.0
SMIN=10.0
MARGIN=2.0
CLR_HF=57.3          # h_f >= D + 57.3
BAND_TOP=-673.7      # row0 y
EDGE=12.0
TR_HALF=3.0
X0,X1=0.0,12598.4252
Y0,Y1=-3937.0079,0.0

def chx(c):
    if c<0: return 100.0
    if c>=25: return XC[CONNS[25]]+100+250
    return XC[CONNS[c]]+100+186

def chan_cols(c):
    if c<0: return None, XC[CONNS[0]]
    if c>=25: return XC[CONNS[25]]+100, None
    return XC[CONNS[c]]+100, XC[CONNS[c+1]]

def chan_W(c):
    lc,rc=chan_cols(c)
    if c<0: return XC[CONNS[0]]-12.0
    if c>=25: return X1-(XC[CONNS[25]]+100)
    return rc-lc

# ---------- coloring ----------
keys=sorted(NETS)
spans={k:(min(chx(t['ch']) for t in v),max(chx(t['ch']) for t in v)) for k,v in NETS.items()}
la={k:spans[k][0] for k in keys}; ra={k:spans[k][1] for k in keys}
def partial(a,b):
    if ra[a]<=la[b]+1e-9 or ra[b]<=la[a]+1e-9: return False
    if (la[a]<=la[b] and ra[b]<=ra[a]) or (la[b]<=la[a] and ra[a]<=ra[b]): return False
    return True
adj={k:set() for k in keys}
for i in range(len(keys)):
    for j in range(i+1,len(keys)):
        if partial(keys[i],keys[j]): adj[keys[i]].add(keys[j]); adj[keys[j]].add(keys[i])

def dsatur():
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
    return color

def u_assign(color):
    U={}
    for c in range(-1,26):
        lc,rc=chan_cols(c)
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
    return U

def pad_dirmin(k,i,t,U):
    c=t['ch']; x_t=U[(k,i)]; lc,rc=chan_cols(c)
    ds=[]
    if lc is not None and x_t>lc+1: ds.append(x_t-lc)
    if rc is not None and x_t<rc-1: ds.append(rc-x_t)
    return min(ds) if ds else 0.0

def compute_req(U):
    REQ={}
    for k,v in NETS.items():
        rr=0.0
        for i,t in enumerate(v):
            D=pad_dirmin(k,i,t,U)
            d0=abs(U[(k,i)]-t['x'])
            rr=max(rr, D+CLR_HF+SMIN+MARGIN)
            # vertical must go up: y_pad+d0 <= y_f
            rr=max(rr, d0-100*t['row']+SMIN+MARGIN)
        REQ[k]=rr
    return REQ

def children_map(ks):
    parent={}
    for k in ks:
        cont=[n for n in ks if n!=k and la[n]<=la[k] and ra[k]<=ra[n] and (la[n]<la[k] or ra[n]>ra[k])]
        if cont: parent[k]=min(cont,key=lambda n:(ra[n]-la[n]))
    ch=collections.defaultdict(list)
    for k,p in parent.items(): ch[p].append(k)
    return ch

def lane_assign(color,REQ):
    lane={}
    for L in range(6):
        ks=[k for k in keys if color[k]==L]
        ch=children_map(ks)
        memo={}
        def get(k):
            if k in memo: return memo[k]
            memo[k]=REQ[k]
            cl=[get(c) for c in ch[k]]
            val=max([REQ[k]]+[x+12.0 for x in cl])
            memo[k]=val
            return val
        for k in sorted(ks,key=lambda k:-(ra[k]-la[k])): get(k)
        for k in ks: lane[k]=memo[k]
    return lane

def stats(color,REQ,U):
    out=[]
    lane=lane_assign(color,REQ)
    for L in range(6):
        ks=[k for k in keys if color[k]==L]
        chcnt=collections.Counter()
        for k in ks:
            for t in NETS[k]: chcnt[t['ch']]+=1
        out.append((len(ks),max(lane[k] for k in ks) if ks else 0,max(chcnt.values()) if chcnt else 0))
    return out,lane

color=dsatur()
U=u_assign(color); REQ=compute_req(U)
st,lane=stats(color,REQ,U)
print('initial',st)
print('color counts',collections.Counter(color.values()))
