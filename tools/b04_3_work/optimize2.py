import layout_model2 as L
import itertools

BOARD_BOT = -3228.3465
EDGE = 11.8
TYPES = {
 'A': [('U7065',-500),('U7066',-1480),('U7112',-2460)],        # 20p x3
 'B': [('U7081',-700),('U7082',-2080)],                        # 28p x2
 'C': [('U7071',-500),('U7072',-1480)],                        # 20p x2
 'D': [('U7083',-700),('U7084',-2080)],                        # 28p x2
 'E': [('U7103',-395),('U7104',-1175),('U7089',-1955),('U7090',-2735)],
 'F': [('U7093',-445),('U7094',-1225),('U7098',-2005),('U7099',-2785)],
 'G': [('U7068',-395),('U7069',-1175),('U7070',-1955),('U7073',-2735)],
 'H': [('U7074',-445),('U7075',-1225),('U7076',-2005)],
}
def pads_of(t, dy):
    out=[]
    for d,y in TYPES[t]:
        out += L.pads_rot90(d, 0.0, y+dy)
    return out
def hx_of(t): return L.GEO[L.KIND[TYPES[t][0][0]]][0]
def ok(t,dy):
    p=pads_of(t,dy)
    return (min(q[1]-q[3]-q[4] for q in p)-BOARD_BOT>=EDGE) and ((0.0-max(q[1]+q[3]+q[4] for q in p))>=EDGE)
def min_gap(t1,t2,d1,d2,target=10.0):
    A=pads_of(t1,d1); B=pads_of(t2,d2)
    h1,h2=hx_of(t1),hx_of(t2); sh=h1+h2
    def clear(g):
        return min(L.dist(a,(b[0]+sh+g,b[1],b[2],b[3],b[4])) for a in A for b in B)
    lo,hi=20.0,200.0
    for _ in range(45):
        mid=(lo+hi)/2
        if clear(mid)>=target: hi=mid
        else: lo=mid
    return hi
def span(order, dys, target):
    gs=[min_gap(order[i],order[i+1],dys[i],dys[i+1],target) for i in range(len(order)-1)]
    return sum(2*hx_of(t) for t in order)+sum(gs), gs
def optimize(order, target=10.0):
    dys=[0]*len(order)
    best=span(order,dys,target)[0]
    for _ in range(10):
        imp=False
        for i in range(len(order)):
            cand=[(span(order,dys[:i]+[d]+dys[i+1:],target)[0],d)
                  for d in range(0,100,10) if ok(order[i],d)]
            if not cand: continue
            s,d=min(cand)
            if s<best-0.01: dys[i]=d; best=s; imp=True
        if not imp: break
    return span(order,dys,target), dys

orders=[list('ABCDEEGH'), list('ACBDEEGH'), list('ABDCE EGH'.replace(' ','')),
        list('ABDCEFGH')[:8], list('BBACEEGH').__class__(['B','D','A','C','E','F','G','H'])]
seen=set()
res=[]
for o in orders:
    if tuple(sorted(o))!=tuple(sorted('ABCDEEGH')): continue
    if tuple(o) in seen: continue
    seen.add(tuple(o))
    (s,gs),dys=optimize(o)
    res.append((s,o,gs,dys))
for s,o,gs,dys in sorted(res):
    print('%.1f %s dys=%s gaps=%s'%(s,''.join(o),dys,[round(g,1) for g in gs]))
print('\nbudget: first pad 219 -> max right pad 3731.95 => span %.1f'%(3731.95-219))
