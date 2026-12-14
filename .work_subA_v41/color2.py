import json,collections
exec(open('.work_subA_v41/analyze1.py').read().split('# partial overlap graph coloring')[0])
keys=list(nets)
la={k:spans[k][0] for k in keys}; ra={k:spans[k][1] for k in keys}
def partial(a,b):
    if ra[a]<=la[b]+1e-9 or ra[b]<=la[a]+1e-9: return False
    if (la[a]<=la[b] and ra[b]<=ra[a]) or (la[b]<=la[a] and ra[a]<=ra[b]): return False
    return True
adj={k:set() for k in keys}
for i in range(len(keys)):
    for j in range(i+1,len(keys)):
        if partial(keys[i],keys[j]):
            adj[keys[i]].add(keys[j]); adj[keys[j]].add(keys[i])
# DSATUR
color={}
uncol=set(keys)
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
print('DSATUR colors',max(color.values())+1,collections.Counter(color.values()))
# clique estimate: greedy on induced subgraph repeatedly
best_clique=[]
for k in sorted(keys,key=lambda k:-len(adj[k]))[:60]:
    cl=[k]
    cand=set(adj[k])
    while cand:
        nxt=max(cand,key=lambda n:len(adj[n]&cand))
        cl.append(nxt); cand &= adj[nxt]
    if len(cl)>len(best_clique): best_clique=cl
print('max clique',len(best_clique),best_clique[:10])
