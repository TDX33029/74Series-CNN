import layout_model2 as L
import itertools

BOARD_BOT=-3228.3465; EDGE=11.8
TYPES = {
 'A': [('U7065',-500),('U7066',-1480),('U7112',-2460)],
 'B': [('U7081',-700),('U7082',-2080)],
 'C': [('U7071',-500),('U7072',-1480)],
 'D': [('U7083',-700),('U7084',-2080)],
 'E': [('U7103',-395),('U7104',-1175),('U7089',-1955),('U7090',-2735)],
 'F': [('U7093',-445),('U7094',-1225),('U7098',-2005),('U7099',-2785)],
 'G': [('U7068',-395),('U7069',-1175),('U7070',-1955),('U7073',-2735)],
 'H': [('U7074',-445),('U7075',-1225),('U7076',-2005)],
}
DS = [0,25,50,75]
_cache={}
def pads_of(t,dy):
    key=(t,dy)
    if key in _cache: return _cache[key]
    out=[]
    for d,y in TYPES[t]: out += L.pads_rot90(d,0.0,y+dy)
    _cache[key]=out; return out
def hx_of(t): return L.GEO[L.KIND[TYPES[t][0][0]]][0]
def ok(t,dy):
    p=pads_of(t,dy)
    return (min(q[1]-q[3]-q[4] for q in p)-BOARD_BOT>=EDGE) and ((0.0-max(q[1]+q[3]+q[4] for q in p))>=EDGE)
def gap(t1,t2,d1,d2,target):
    A=pads_of(t1,d1); B=pads_of(t2,d2); sh=hx_of(t1)+hx_of(t2)
    def clear(g): return min(L.dist(a,(b[0]+sh+g,b[1],b[2],b[3],b[4])) for a in A for b in B)
    lo,hi=20.0,220.0
    for _ in range(45):
        mid=(lo+hi)/2
        if clear(mid)>=target: hi=mid
        else: lo=mid
    return hi

def best_chain(order,target):
    n=len(order)
    G={}
    for i in range(n-1):
        for d1 in DS:
            for d2 in DS:
                G[(i,d1,d2)]=gap(order[i],order[i+1],d1,d2,target)
    # DP
    import math
    dp={d:0.0 for d in DS if ok(order[0],d)}
    prev=[{}]
    for i in range(1,n):
        ndp={}; pv={}
        for d2 in DS:
            if not ok(order[i],d2): continue
            bestd=1e9; bi=None
            for d1 in dp:
                c=dp[d1]+G[(i-1,d1,d2)]
                if c<bestd: bestd=c; bi=d1
            if bi is not None: ndp[d2]=bestd; pv[d2]=bi
        dp=ndp; prev.append(pv)
    if not dp: return None
    lend=min(dp,key=dp.get)
    dys=[lend]
    for i in range(n-1,0,-1):
        lend=prev[i][lend]; dys.append(lend)
    dys.reverse()
    gs=[G[(i,dys[i],dys[i+1])] for i in range(n-1)]
    return sum(2*hx_of(t) for t in order)+sum(gs), dys, gs

for target in (10,9,8,7):
    best=None
    for order in [list('ABCDEEGH'),list('ABDCEEGH'),list('ACBDEEGH'),list('ABDCFEGH'),list('ACDBFEGH')]:
        r=best_chain(order,target)
        if r and (best is None or r[0]<best[0]): best=(r[0],''.join(order),r[1],r[2])
    print('target',target,'best span %.1f'%best[0],best[1],'dys',best[2],'gaps',[round(g,1) for g in best[3]])
