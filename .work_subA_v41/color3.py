import sys; sys.path.insert(0,'.work_subA_v41')
from base import *
import collections,random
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
# DSATUR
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
print('DSATUR',collections.Counter(color.values()))
# local search: move nets from big classes to smaller if no conflict and keeps depth
def stats(color):
    out=[]
    for L in range(6):
        ks=[k for k in keys if color[k]==L]
        cnt=collections.Counter()
        for k in ks:
            for t in NETS[k]: cnt[t['ch']]+=1
        out.append((len(ks),max(cnt.values()) if cnt else 0))
    return out
def depth_of(ks):
    dmax=0
    for k in ks:
        d=0
        for n in ks:
            if n!=k and la[n]<=la[k] and ra[k]<=ra[n] and (la[n]<la[k] or ra[n]>ra[k]): d+=1
        dmax=max(dmax,d)
    return dmax
print('classes',stats(color))
for L in range(6):
    ks=[k for k in keys if color[k]==L]
    print('L',L,'nets',len(ks),'depth',depth_of(ks))
