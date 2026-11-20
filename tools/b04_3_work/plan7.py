import layout_model2 as L
BOARD_BOT=-3228.3465; EDGE=11.8

# column definitions: (type, [designators], base y list)
COLS = [
 ('c1',156.3,[('U7065',-500),('U7066',-1480),('U7112',-2460)]),
 ('c2',307.1,[('U7081',-700),('U7082',-2080)]),
 ('c3',307.1,[('U7083',-700),('U7084',-2080)]),
 ('c4',156.3,[('U7071',-500),('U7072',-1480),('U7099',-2360)]),
 ('c5',150.0,[('U7103',-395),('U7104',-1175),('U7089',-1955),('U7090',-2735)]),
 ('c6',150.0,[('U7093',-445),('U7094',-1225),('U7068',-2005),('U7074',-2785)]),
 ('c7',144.9,[('U7069',-395),('U7075',-1175),('U7070',-1955),('U7076',-2735)]),
]
BAND=[('U7073',985.0,-2995.0),('U7098',1765.0,-2995.0)]

def pads_col(ci,x,dy):
    out=[]
    for d,y in COLS[ci][2]: out += L.pads_rot90(d,x,y+dy)
    return out
def hx(ci): return COLS[ci][1]
def okcol(ci,dy):
    p=pads_col(ci,0,dy)
    return (min(q[1]-q[3]-q[4] for q in p)-BOARD_BOT>=EDGE) and ((0.0-max(q[1]+q[3]+q[4] for q in p))>=EDGE)
def min_gap(ci,cj,d1,d2,target=10.0):
    A=pads_col(ci,0,d1); B=pads_col(cj,0,d2); sh=hx(ci)+hx(cj)
    def clear(g): return min(L.dist(a,(b[0]+sh+g,b[1],b[2],b[3],b[4])) for a in A for b in B)
    lo,hi=20.,200.
    for _ in range(45):
        mid=(lo+hi)/2
        if clear(mid)>=target: hi=mid
        else: lo=mid
    return hi
def build(dys,target=10.0):
    gs=[min_gap(i,i+1,dys[i],dys[i+1],target) for i in range(len(COLS)-1)]
    xs=[]; x=219.0+hx(0); xs.append(x)
    for i in range(len(COLS)-1):
        x=x+hx(i)+gs[i]+hx(i+1); xs.append(x)
    return xs,gs
if __name__=='__main__':
    import itertools
    best=None
    for dys in itertools.product([0,50],repeat=7):
        if not all(okcol(i,dys[i]) for i in range(7)): continue
        xs,gs=build(list(dys))
        span=xs[-1]+hx(6)-219.0
        if best is None or span<best[0]: best=(span,dys,xs,gs)
    span,dys,xs,gs=best
    print('span %.1f dys %s'%(span,dys))
    print('gaps',[round(g,1) for g in gs])
    print('xs',[round(v,1) for v in xs],'last pad',round(xs[-1]+hx(6),1))
    # full evaluation incl band
    place=[]
    for i,(nm,h,chips) in enumerate(COLS):
        for d,y in chips: place.append((d,xs[i],y+dys[i],90))
    for d,x,y in BAND: place.append((d,x,y,0))
    worst,hw,ew=L.evaluate(place)
    print('MIN chip-chip %.2f  header %.2f  edge %.2f'%(worst[0][0],hw[0][0],ew[0][0]))
