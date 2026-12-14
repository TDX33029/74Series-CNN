import sys,json,collections,math,random
sys.path.insert(0,'.work_subA_v41')
from base import *

PITCH=24.0; SMIN=10.0; MARGIN=2.0; CLR_HF=57.3
BAND_TOP=-673.7; X0,X1=0.0,12598.4252; Y0,Y1=-3937.0079,0.0
GRID=0.5
def snap(v): return round(v/GRID)*GRID

def chan_cols(c):
    if c<0: return None, XC[CONNS[0]]
    if c>=25: return XC[CONNS[25]]+100, None
    return XC[CONNS[c]]+100, XC[CONNS[c+1]]
def chan_W(c):
    if c<0: return XC[CONNS[0]]-12.0
    if c>=25: return X1-(XC[CONNS[25]]+100)
    lc,rc=chan_cols(c); return rc-lc

keys=sorted(NETS)

def u_assign(color):
    U={}
    for c in range(-1,26):
        lc,rc=chan_cols(c)
        walls=('L','R') if (lc is not None and rc is not None) else (('L',) if lc is not None else ('R',))
        for wall in walls:
            lst=[]
            for k in keys:
                v=NETS[k]
                for i,t in enumerate(v):
                    if t['ch']==c and t['wall']==wall: lst.append((color[k],t['row'],k,i))
            lst.sort()
            for L in range(6):
                sub=[x for x in lst if x[0]==L]
                for n,(L2,row,k,i) in enumerate(sub):
                    if wall=='L': x_t=lc+50+PITCH*n
                    else: x_t=rc-50-PITCH*n
                    U[(k,i)]=snap(x_t)
    return U

def pad_fillet(k,i,U):
    """return (D, fdir, x_t, ceil)"""
    t=NETS[k][i]; c=t['ch']; x_t=U[(k,i)]; lc,rc=chan_cols(c)
    cands=[]
    if lc is not None and x_t>lc+1: cands.append((x_t-lc,1.0))
    if rc is not None and x_t<rc-1: cands.append((rc-x_t,-1.0))
    if not cands: cands=[(0.0,1.0)]
    D,fd=min(cands,key=lambda z:z[0])
    return D,fd,x_t,x_t+fd*SMIN

def run_interval(k,U):
    es=[pad_fillet(k,i,U)[3] for i in range(len(NETS[k]))]
    return min(es),max(es)

def compute_req(k,U):
    rr=0.0
    for i,t in enumerate(NETS[k]):
        D,fd,x_t,xe=pad_fillet(k,i,U)
        d0=abs(x_t-t['x'])
        rr=max(rr, D+CLR_HF+SMIN+MARGIN, d0-100*t['row']+SMIN+MARGIN)
    return rr

def conflicts(color,U):
    """build conflict graph given actual run intervals"""
    IV={k:run_interval(k,U) for k in keys}
    def ov(a,b):
        (a1,a2),(b1,b2)=IV[a],IV[b]
        if a2<=b1+1e-9 or b2<=a1+1e-9: return 0
        if (a1<=b1+1e-9 and b2<=a2+1e-9) or (b1<=a1+1e-9 and a2<=b2+1e-9): return 1
        return 2
    G={k:set() for k in keys}
    for i in range(len(keys)):
        for j in range(i+1,len(keys)):
            a,b=keys[i],keys[j]
            o=ov(a,b)
            if o==2: G[a].add(b); G[b].add(a)
            elif o==1:
                # containment: ancestor/descendant -> interior trunk check
                if IV[a][0]<=IV[b][0] and IV[b][1]<=IV[a][1]: anc,desc=a,b
                else: anc,desc=b,a
                # trunk of anc inside desc interval?
                bad=False
                for i2,t in enumerate(NETS[anc]):
                    x_t=U[(anc,i2)]
                    if IV[desc][0]+1e-9 < x_t < IV[desc][1]-1e-9: bad=True;break
                if bad: G[a].add(b); G[b].add(a)
    return G,IV

def dsatur(G):
    color={}; uncol=set(keys)
    while uncol:
        best=None;bs=(-1,-1)
        for k in uncol:
            sat=len({color[n] for n in G[k] if n in color})
            sc=(sat,len(G[k]))
            if sc>bs: bs=sc;best=k
        used={color[n] for n in G[best] if n in color}
        c=0
        while c in used: c+=1
        color[best]=c; uncol.discard(best)
    return color

def containment(ks,IV):
    parent={}
    for k in ks:
        cont=[n for n in ks if n!=k and IV[n][0]<=IV[k][0]+1e-9 and IV[k][1]<=IV[n][1]-0+1e-9 and (IV[n]!=IV[k])]
        # proper contain: strictly larger
        cont=[n for n in cont if IV[n][1]-IV[n][0] > IV[k][1]-IV[k][0]-1e-9]
        if cont: parent[k]=min(cont,key=lambda n:IV[n][1]-IV[n][0])
    ch=collections.defaultdict(list)
    for k,p in parent.items(): ch[p].append(k)
    return ch

def layer_lane(ks,REQ,IV):
    ch=containment(ks,IV); memo={}
    def get(k):
        if k in memo: return memo[k]
        memo[k]=REQ[k]
        cl=[get(c) for c in ch[k]]
        memo[k]=max([REQ[k]]+[x+12.0 for x in cl])
        return memo[k]
    for k in sorted(ks,key=lambda k:-(IV[k][1]-IV[k][0])): get(k)
    return memo
