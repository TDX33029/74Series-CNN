import json, sys, math, re
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\tools\b06_1_work')
from padgeom import rot_pads, comp_extent, BY

EDGE=11.8; ROW_GAP=80.0
COLS = [
    ['U8068','U8069','U8070','U8071'],
    ['U8074','U8075','U8076','U8077'],
    ['U8066','U8067','U8144'],
    ['U8072','U8073','U8187'],
    ['U8082','U8083'],
    ['U8084','U8085'],
    ['U8090','U8091','U8092','U8093'],
    ['U8095','U8096','U8097','U8098'],
]

def pads_rel(des,rot):
    out=[]
    for n,x,y,poly,pad in rot_pads(des,rot):
        r=max(pad[1],pad[2])/2.0
        out.append((x,y,r))
    return out

def col_y(col,rot):
    ys=[]
    cy=-(EDGE+max(abs(p[2])+max(abs(q[1]) for q in p[3]) for p in rot_pads(col[0],rot)))
    ys.append(cy)
    for a,b in zip(col,col[1:]):
        cy-=(comp_extent(a,rot)[1]+comp_extent(b,rot)[1]+ROW_GAP)
        ys.append(cy)
    return ys

def col_pads(col,rot,off):
    out=[]
    for d,cy in zip(col, col_y(col,rot)):
        for x,y,r in pads_rel(d,rot):
            out.append((x, cy-off+y, r))
    return out

def pitch(pa,pb,T):
    best=-1e9
    for xa,ya,ra in pa:
        for xb,yb,rb in pb:
            dy=yb-ya; R=ra+rb+T
            if abs(dy)>=R:
                v=xa-xb
            else:
                v=xa-xb+math.sqrt(R*R-dy*dy)
            if v>best: best=v
    return best

def solve(T=6.5, step=5):
    offs=list(range(0,100,step))
    n=len(COLS)
    starts={}
    hdr=[(45,-70-100*k,31.5) for k in range(32)]+[(145,-70-100*k,31.5) for k in range(32)]
    for rot in (90,270):
        for off in offs:
            ps=col_pads(COLS[0],rot,off)
            lo=100.0; hi=400.0
            def ok(cx):
                for x,y,r in ps:
                    if cx+x-r<EDGE: return False
                    for hx,hy,hr in hdr:
                        if (cx+x-hx)**2+(y-hy)**2 < (r+hr+T)**2: return False
                return True
            if not ok(hi): continue
            for _ in range(30):
                mid=(lo+hi)/2
                if ok(mid): hi=mid
                else: lo=mid
            starts[(rot,off)]=hi
    dp={}; par={}
    for (rot,off),s in starts.items():
        dp[(0,rot,off)]=s; par[(0,rot,off)]=None
    allpads={}
    for i,col in enumerate(COLS):
        for rot in (90,270):
            for off in offs:
                allpads[(i,rot,off)]=col_pads(col,rot,off)
    for i in range(1,n):
        for rot in (90,270):
            for off in offs:
                best=1e18; bp=None
                for prot in (90,270):
                    for poff in offs:
                        key=(i-1,prot,poff)
                        if key not in dp: continue
                        d=pitch(allpads[key], allpads[(i,rot,off)], T)
                        cand=dp[key]+d
                        if cand<best: best=cand; bp=key
                if bp is not None and best<1e17:
                    dp[(i,rot,off)]=best; par[(i,rot,off)]=bp
    end=min((k for k in dp if k[0]==n-1), key=lambda k: dp[k]+max(x+r for x,y,r in allpads[k]))
    seq=[]; k=end
    while k is not None:
        seq.append(k); k=par[k]
    seq.reverse()
    maxedge=dp[end]+max(x+r for x,y,r in allpads[end])
    return T,seq,dp[end],maxedge,allpads,offs

if __name__=='__main__':
    for T in (8,7,6.5):
        for step in (5,2):
            T2,seq,x0,maxedge,allpads,offs=solve(T,step)
            print('T=%.1f step=%d left=%.2f rightedge=%.2f offsets=%s rots=%s'%(T,step,x0,maxedge,[s[2] for s in seq],[s[1] for s in seq]))
