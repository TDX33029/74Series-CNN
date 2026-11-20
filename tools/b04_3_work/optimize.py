import layout_model2 as L
import math

# 8-column 24-chip plan (base y from top constraint)
BASE = [
 [('U7065',-500),('U7066',-1480),('U7112',-2460)],
 [('U7081',-700),('U7082',-2080)],
 [('U7071',-500),('U7072',-1480)],
 [('U7083',-700),('U7084',-2080)],
 [('U7103',-395),('U7104',-1175),('U7089',-1955),('U7090',-2735)],
 [('U7093',-445),('U7094',-1225),('U7098',-2005),('U7099',-2785)],
 [('U7068',-395),('U7069',-1175),('U7070',-1955),('U7073',-2735)],
 [('U7074',-445),('U7075',-1225),('U7076',-2005)],
]
BOARD_BOT = -3228.3465
EDGE = 11.8

def col_pads(ci, dy):
    hx = L.GEO[L.KIND[BASE[ci][0][0]]][0]
    out=[]
    for d,y in BASE[ci]:
        out += L.pads_rot90(d, 0.0, y+dy)
    return out, hx

def bottom_ok(ci, dy):
    p,hx = col_pads(ci,dy)
    return min(p[1]-p[3]-p[4] for p in p) - BOARD_BOT >= EDGE
def top_ok(ci, dy):
    p,hx = col_pads(ci,dy)
    return (0.0 - max(p[1]+p[3]+p[4] for p in p)) >= EDGE

def min_gap(ci, cj, dyi, dyj, target=12.0):
    A,hx1 = col_pads(ci,dyi); B,hx2 = col_pads(cj,dyj)
    # local coords: column center x=0 for both; gap = distance between pad center columns
    def clear(g):
        return min(L.dist((a[0]-hx1, a[1],a[2],a[3],a[4]), (b[0]+g, b[1],b[2],b[3],b[4])) for a in A for b in B)
    lo,hi=30.0,160.0
    for _ in range(40):
        mid=(lo+hi)/2
        if clear(mid)>=target: hi=mid
        else: lo=mid
    return hi

def total(dys, target=12.0):
    gs=[min_gap(i,i+1,dys[i],dys[i+1],target) for i in range(7)]
    hx=[L.GEO[L.KIND[BASE[i][0][0]]][0] for i in range(8)]
    span=sum(2*h for h in hx)+sum(gs)
    return span, gs

def valid(dys):
    return all(bottom_ok(i,dys[i]) and top_ok(i,dys[i]) for i in range(8))

best=None
dys=[0]*8
assert valid(dys)
cur=total(dys)
for it in range(6):
    improved=False
    for i in range(8):
        cand=[]
        for d in range(0,100,10):
            t=dys[:]; t[i]=d
            if not valid(t): continue
            s,_=total(t)
            cand.append((s,d))
        if not cand: continue
        s,d=min(cand)
        if s < cur[0]-0.01:
            dys[i]=d; cur=(s,total(dys)[1]); improved=True
    if not improved: break
print('offsets',dys)
span,gs=total(dys)
print('span %.1f  gaps %s'%(span,[round(g,1) for g in gs]))
print('available 3507 (first pad 225, LED 3847)')
# show actual column x positions and last pad
hx=[L.GEO[L.KIND[BASE[i][0][0]]][0] for i in range(8)]
x=225+hx[0]; xs=[x]
for i in range(7):
    x = x + hx[i] + gs[i] + hx[i+1]; xs.append(x)
print('xs',[round(v,1) for v in xs])
print('last right pad', round(xs[-1]+hx[-1],1))
