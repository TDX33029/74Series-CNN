import sys,json,collections,random
sys.path.insert(0,'.work_subA_v41')
from lib2 import *

def build_graph_balance(G,IV,iters=25000,seed=7):
    random.seed(seed)
    keys_s=keys
    def stats(color):
        U=u_assign(color)
        REQ={k:compute_req(k,U) for k in keys}
        pen=0.0; info=[]
        for L in range(6):
            ks=[k for k in keys if color[k]==L]
            if not ks: info.append((0,0,0)); continue
            # per channel/wall load
            lwall=collections.Counter()
            for k in ks:
                for t in NETS[k]: lwall[(t['ch'],t['wall'])]+=1
            ld=max(lwall.values())
            lane=layer_lane(ks,REQ,IV)
            mx=max(lane.values())
            info.append((len(ks),ld,mx))
            if ld>12: pen+=(ld-12)**2*80
            if len(ks)>58: pen+=(len(ks)-58)**2*5
            if mx>640: pen+=(mx-640)**2*0.5
            else: pen+=0.0001*mx
        return pen,info,U,REQ
    color=dsatur(G)
    cur,info,U,REQ=stats(color)
    best=dict(color); bestpen=cur; bestrest=(info,U,REQ)
    print('start',round(cur,1),info)
    for it in range(iters):
        L=random.randrange(6)
        ks=[k for k in keys if color[k]==L]
        if not ks: continue
        k=random.choice(ks)
        L2=random.randrange(6)
        if L2==L: continue
        if any(color[n]==L2 for n in G[k]): continue
        old=color[k]; color[k]=L2
        p,info2,U2,REQ2=stats(color)
        if p<cur-1e-9:
            cur=p
            if p<bestpen: bestpen=p;best=dict(color);bestrest=(info2,U2,REQ2)
        else: color[k]=old
    color=best
    return color,bestpen,bestrest

# ---- iterative refinement ----
G=None
for rnd in range(4):
    color=dsatur(G) if G is not None else dsatur({k:set() for k in keys})
    U=u_assign(color)
    G,IV=conflicts(color,U)
    n2=sum(len(v) for v in G.values())//2
    print('round',rnd,'edges',n2)
    color,pen,rest=build_graph_balance(G,IV,iters=20000,seed=7+rnd)
    U=u_assign(color)
    G2,IV2=conflicts(color,U)
    print(' after balance: classes',sorted(collections.Counter(color.values()).items()),'pen',round(pen,1))
    print(' info',rest[0])
    # check validity of coloring against G2
    bad=0
    for a in keys:
        for b in G2[a]:
            if color[a]==color[b]: bad+=1
    print(' conflict violations',bad)
json.dump(color,open('.work_subA_v41/color2.json','w'))
