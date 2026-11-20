import json, sys, math
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\tools\b06_1_work')
from padgeom import rot_pads, comp_extent, BY
from clear import shape_of, gap, bbox
import re

EDGE=11.8; ROW_GAP=80.0; BODY_GAP=8.0; TARGET=6.5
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
OFFS=[56,96,32,72,12,52,26,66]
ROTS=[90,90,90,90,90,270,90,270]

def pad_ymax(des,rot): return max(abs(q[1]) for p in rot_pads(des,rot) for q in p[3])
def body_half(des):
    fp=BY[des]['fp']; m=re.search(r'-W([0-9.]+)',fp); w=float(m.group(1)) if m else 7.6
    return w*39.3701/2.0
def col_y(col,rot):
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

ys=[[y-OFFS[i] for y in col_y(col,ROTS[i])] for i,col in enumerate(COLS)]
bh=[max(body_half(d) for d in c) for c in COLS]
# start: exact min cx for column 1 against header
header=[]
for k in range(32):
    for hx in (45,145):
        header.append(('J',str(k),shape_of(['ELLIPSE',63,63],hx,-70-100*k)))
ps0=[]
cx=350.0
for _ in range(6):
    ps0=[p for d,cy in zip(COLS[0],ys[0]) for p in pads_at(d,cx,cy,ROTS[0])]
    clr=minclr(header,ps0)
    edge=min(bbox(p[2])[0] for p in ps0)
    if clr<TARGET: cx+= (TARGET-clr)
    if edge<EDGE+1: cx+= (EDGE+1-edge)
xs=[cx]; bycol=[ps0]
print('c1 cx=%.2f clr_header=%.2f leftpad=%.2f'%(cx,minclr(header,ps0),min(bbox(p[2])[0] for p in ps0)))
for ci in range(1,len(COLS)):
    prev=[p for ps in bycol for p in ps]
    def ok(cxx):
        if cxx-bh[ci] < xs[-1]+bh[ci-1]+BODY_GAP-0.01: return False
        ps=[p for d,cy in zip(COLS[ci],ys[ci]) for p in pads_at(d,cxx,cy,ROTS[ci])]
        for p in ps:
            if bbox(p[2])[0] < EDGE: return False
        return minclr(prev,ps)>=TARGET
    lo=xs[-1]+50; hi=xs[-1]+1600
    assert ok(hi), 'col %d infeasible at hi'%(ci+1)
    for _ in range(45):
        mid=(lo+hi)/2
        if ok(mid): hi=mid
        else: lo=mid
    cxx=hi
    xs.append(cxx); bycol.append([p for d,cy in zip(COLS[ci],ys[ci]) for p in pads_at(d,cxx,cy,ROTS[ci])])
for ci,col in enumerate(COLS):
    bb=[bbox(p[2]) for p in bycol[ci]]
    bot=ys[ci][-1]-pad_ymax(col[-1],ROTS[ci])
    print('c%d x=%8.2f rot=%d off=%2d padL=%7.2f padR=%7.2f bottom=%7.1f  %s'%(ci+1,xs[ci],ROTS[ci],OFFS[ci],
          min(b[0] for b in bb),max(b[2] for b in bb),bot,', '.join('%s@%.1f'%(d,y) for d,y in zip(col,ys[ci]))))
for ci in range(len(bycol)-1):
    print('  c%d-c%d exact minclr %.2f bodygap %.1f'%(ci+1,ci+2,minclr(bycol[ci],bycol[ci+1]),(xs[ci+1]-bh[ci+1])-(xs[ci]+bh[ci])))
    print('   minclr(prev-cum) %.2f'%minclr([p for ps in bycol[:ci+1] for p in ps],bycol[ci+1]))
maxx=max(bbox(p[2])[2] for p in bycol[-1])
print('right edge %.2f (LED limit 3764.1)'%maxx)
plan=[]
for ci,col in enumerate(COLS):
    for d,y in zip(col,ys[ci]):
        plan.append([d, round(xs[ci],2), round(y,2), ROTS[ci]])
json.dump({'plan':plan,'cols':[{'x':round(xs[i],2),'rot':ROTS[i],'off':OFFS[i],
           'members':[[d,round(y,2)] for d,y in zip(COLS[i],ys[i])]} for i in range(len(COLS))]},
          open(r'D:\Document\tempPrj\74Series-CNN\tools\b06_1_work\chip_plan.json','w',encoding='utf-8'), indent=1, ensure_ascii=False)
open(r'D:\Document\tempPrj\74Series-CNN\tools\b06_1_work\chip_plan_js.txt','w',encoding='utf-8').write(
    '\n'.join("  ['%s',%s,%s,%s],"%(d,x,y,r) for d,x,y,r in plan))
print('wrote chip_plan.json')
