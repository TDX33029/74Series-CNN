import json, sys, math, re
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\tools\b06_1_work')
from padgeom import rot_pads, comp_extent, BY
from clear import shape_of, gap, bbox

EDGE=11.8; ROW_GAP=80.0; BODY_GAP=8.0
BOARD_BOT=-3228.3465
HEADER=[]
# header pads (right column x=145, left 45) every 100 from -70
for k in range(32):
    for hx in (45,145):
        HEADER.append(('J20501','h',shape_of(['ELLIPSE',63,63],hx,-70-100*k)))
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
def pad_ymax(des,rot=90): return max(abs(q[1]) for p in rot_pads(des,rot) for q in p[3])
def pad_xmax(des,rot=90): return max(abs(q[0]) for p in rot_pads(des,rot) for q in p[3])
def body_half(des):
    fp=BY[des]['fp']; m=re.search(r'-W([0-9.]+)',fp); w=float(m.group(1)) if m else 7.6
    return w*39.3701/2.0
def col_y(col,rot=90):
    ys=[]; cy=-(EDGE+pad_ymax(col[0],rot)); ys.append(cy)
    for a,b in zip(col,col[1:]):
        cy-=(comp_extent(a,rot)[1]+comp_extent(b,rot)[1]+ROW_GAP); ys.append(cy)
    return ys
def pads_at(des,cx,cy,rot):
    return [(des,n,shape_of(pad,cx+x,cy+y)) for n,x,y,poly,pad in rot_pads(des,rot)]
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

def solve(target=6.3, offsets_options=range(0,100,5)):
    bh=[max(body_half(d) for d in c) for c in COLS]
    best_all=None
    for rot0 in (90,270):
        base_y=[col_y(c,rot0 if i==0 else 90) for i,c in enumerate(COLS)]
        # first column
        cands=[]
        for off in offsets_options:
            ys=[y-off for y in base_y[0]]
            if ys[-1]-pad_ymax(COLS[0][-1],rot0) < BOARD_BOT+EDGE: continue
            # find min cx satisfying header + edge
            for xstart in range(188,230,1):
                cx=xstart+max(pad_xmax(d,rot0) for d in COLS[0])
                ps=[p for d,cy in zip(COLS[0],ys) for p in pads_at(d,cx,cy,rot0)]
                if min(bbox(p[2])[0] for p in ps)<EDGE: continue
                if minclr(HEADER,ps)<target: continue
                cands.append((cx,off,ys,ps)); break
        if not cands: continue
        cx0,off0,ys0,ps0=min(cands,key=lambda t:t[0])
        xs=[cx0]; offs=[off0]; rots=[rot0]; bycol=[ps0]
        prev=list(HEADER)+ps0
        okall=True
        for ci in range(1,len(COLS)):
            best=None
            for rot in (90,270):
                bys=[col_y(COLS[ci],rot)]
                bys=[y for y in bys[0]]
                for off in offsets_options:
                    ys=[y-off for y in bys]
                    if ys[-1]-pad_ymax(COLS[ci][-1],rot) < BOARD_BOT+EDGE: continue
                    def ok(cxx):
                        if cxx-bh[ci] < xs[-1]+bh[ci-1]+BODY_GAP: return False
                        ps=[p for d,cy in zip(COLS[ci],ys) for p in pads_at(d,cxx,cy,rot)]
                        if min(bbox(p[2])[0] for p in ps)<EDGE: return False
                        return minclr(prev,ps)>=target
                    lo=xs[-1]+60; hi=xs[-1]+1600
                    if not ok(hi): continue
                    for _ in range(40):
                        mid=(lo+hi)/2
                        if ok(mid): hi=mid
                        else: lo=mid
                    if best is None or hi<best[0]: best=(hi,off,ys,rot,[p for d,cy in zip(COLS[ci],ys) for p in pads_at(d,hi,cy,rot)])
            if best is None:
                okall=False; break
            xs.append(best[0]); offs.append(best[1]); rots.append(best[3]); bycol.append(best[4])
            prev+=best[4]
        if not okall: continue
        maxx=max(bbox(p[2])[2] for p in bycol[-1])
        print(' rot0=%d target=%.1f span right edge=%.2f offsets=%s rots=%s'%(rot0,target,maxx,offs,rots))
        if best_all is None or maxx<best_all[0]: best_all=(maxx,xs,offs,rots,bycol,bh)
    return best_all

if __name__=='__main__':
    for t in (8,7,6.5,6.2):
        r=solve(t)
        if r and r[0]<=3764.1:
            print('FOUND',t,r[0])
            maxx,xs,offs,rots,bycol,bh=r
            for ci,col in enumerate(COLS):
                ys=[y-off for y in col_y(col,rots[ci])]
                print('  c%d x=%.2f rot=%d off=%d %s'%(ci+1,xs[ci],rots[ci],offs[ci],', '.join('%s@%.1f'%(d,y) for d,y in zip(col,ys))))
            for ci in range(len(bycol)-1):
                print('   gap c%d-c%d %.2f'%(ci+1,ci+2,minclr(bycol[ci],bycol[ci+1])))
            json.dump({'xs':xs,'offs':offs,'rots':rots,'cols':COLS},open('chip_solve.json','w'),indent=1)
            break
