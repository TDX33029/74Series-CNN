import json, sys, math, re, itertools
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\tools\b06_1_work')
from padgeom import rot_pads, comp_extent, BY
from clear import shape_of, gap, bbox

EDGE=11.8; ROW_GAP=80.0; BODY_GAP=10.0
BOARD_BOT=-3228.3465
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
def pad_ymax(des): return max(abs(q[1]) for p in rot_pads(des,90) for q in p[3])
def pad_xmax(des): return max(abs(q[0]) for p in rot_pads(des,90) for q in p[3])
def body_half(des):
    fp=BY[des]['fp']; m=re.search(r'-W([0-9.]+)',fp); w=float(m.group(1)) if m else 7.6
    return w*39.3701/2.0
def col_y(col):
    ys=[]; cy=-(EDGE+pad_ymax(col[0])); ys.append(cy)
    for a,b in zip(col,col[1:]):
        cy-=(comp_extent(a,90)[1]+comp_extent(b,90)[1]+ROW_GAP); ys.append(cy)
    return ys
def pads_at(des,cx,cy):
    return [(des,n,shape_of(pad,cx+x,cy+y)) for n,x,y,poly,pad in rot_pads(des,90)]
def minclr(pA,pB):
    best=1e9
    for a in pA:
        ba=bbox(a[2])
        for b in pB:
            bb=bbox(b[2])
            if ba[0]-bb[2]>=best or bb[0]-ba[2]>=best: continue
            if ba[1]-bb[3]>=best or bb[1]-ba[3]>=best: continue
            d=gap(a[2],b[2])
            if d<best: best=d
    return best

def solve(target=8.0, x_start=214.0, offsets_options=range(0,100,10)):
    base_y=[col_y(c) for c in COLS]
    bh=[max(body_half(d) for d in c) for c in COLS]
    xs=[]; offs=[]; bycol=[]
    off0=0
    offs.append(off0)
    ys0=[y-off0 for y in base_y[0]]
    cx=x_start+max(pad_xmax(d) for d in COLS[0])
    xs.append(cx)
    bycol.append([p for d,cy in zip(COLS[0],ys0) for p in pads_at(d,cx,cy)])
    for ci in range(1,len(COLS)):
        prev=[p for ps in bycol for p in ps]
        best=None
        for off in offsets_options:
            ys=[y-off for y in base_y[ci]]
            # bottom check
            if ys[-1]-pad_ymax(COLS[ci][-1]) < BOARD_BOT+EDGE+0.01: continue
            def ok(cxx):
                if cxx-bh[ci] < xs[-1]+bh[ci-1]+BODY_GAP: return False
                ps=[p for d,cy in zip(COLS[ci],ys) for p in pads_at(d,cxx,cy)]
                for p in ps:
                    if bbox(p[2])[0] < EDGE: return False
                return minclr(prev,ps) >= target
            lo=xs[-1]+60; hi=xs[-1]+1600
            if not ok(hi): continue
            for _ in range(45):
                mid=(lo+hi)/2
                if ok(mid): hi=mid
                else: lo=mid
            if best is None or hi<best[0]: best=(hi,off,ys)
        if best is None:
            print('col',ci+1,'infeasible'); return None
        cx,off,ys=best
        xs.append(cx); offs.append(off)
        bycol.append([p for d,cy in zip(COLS[ci],ys) for p in pads_at(d,cx,cy)])
    return xs,offs,base_y,bycol,bh

if __name__=='__main__':
    for target in (10,9,8,7,6.5):
        r=solve(target)
        if not r: continue
        xs,offs,base_y,bycol,bh=r
        maxx=max(bbox(p[2])[2] for p in bycol[-1])
        print('target %.1f: right pad edge %.2f (limit 3764.1) offsets %s'%(target,maxx,offs))
        if maxx<=3764.1:
            for ci,off in enumerate(offs):
                ys=[y-off for y in base_y[ci]]
                print('  c%d x=%.2f off=%d %s'%(ci+1,xs[ci],off,', '.join('%s@%.1f'%(d,y) for d,y in zip(COLS[ci],ys))))
            for ci in range(len(bycol)-1):
                print('   gap c%d-c%d %.2f'%(ci+1,ci+2,minclr(bycol[ci],bycol[ci+1])))
            break
