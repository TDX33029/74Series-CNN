import json, sys, math, re
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\tools\b06_1_work')
from padgeom import rot_pads, comp_extent, BY
from clear import shape_of, gap, bbox

EDGE = 11.8
ROW_GAP = 80.0
TARGET = 8.0
X_START = 222.0
BOARD_TOP = 0.0
BOARD_BOT = -3228.3465
BODY_GAP = 12.0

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
ROW_GAPS = {}
OFFSETS = [0,50,0,50,0,50,0,50]

def pad_ymax(des):
    return max(abs(q[1]) for p in rot_pads(des,90) for q in p[3])
def pad_xmax(des):
    return max(abs(q[0]) for p in rot_pads(des,90) for q in p[3])

def body_half(des):
    fp = BY[des]['fp']
    m = re.search(r'-W([0-9.]+)', fp)
    w = float(m.group(1)) if m else 7.6
    return w*39.3701/2.0

def col_y(col, gaps):
    ys=[]; cy = -(EDGE + pad_ymax(col[0])); ys.append(cy)
    for i,(a,b) in enumerate(zip(col, col[1:])):
        La = comp_extent(a,90)[1]; Lb = comp_extent(b,90)[1]
        g = gaps[i] if i < len(gaps) else ROW_GAP
        cy -= (La+Lb+g); ys.append(cy)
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

def main():
    ys=[[y-OFFSETS[i] for y in col_y(col, ROW_GAPS.get(i,[]))] for i,col in enumerate(COLS)]
    # bottom check
    for i,col in enumerate(COLS):
        bot = ys[i][-1] - pad_ymax(col[-1])
        print('c%d bottom pad edge %.2f (min %.2f) height=%.2f' % (i+1, bot, BOARD_BOT+EDGE, -(ys[i][0]-pad_ymax(col[0]))+(-ys[i][-1]+pad_ymax(col[-1]))))
        assert bot >= BOARD_BOT+EDGE-0.01, 'column %d too tall'%(i+1)
    bh=[max(body_half(d) for d in col) for col in COLS]
    x=[]; bycol=[]
    cx = X_START + max(pad_xmax(d) for d in COLS[0]) - max(pad_xmax(d) for d in COLS[0])  # placeholder
    # first column: left pad edge = X_START -> use max pad protrusion of first chip
    cx = X_START + max(pad_xmax(d) for d in COLS[0])
    x.append(cx)
    bycol.append([p for d,cy in zip(COLS[0],ys[0]) for p in pads_at(d,cx,cy)])
    for ci in range(1,len(COLS)):
        prev=[p for ps in bycol for p in ps]
        def ok(cxx):
            if cxx - bh[ci] < x[-1] + bh[ci-1] + BODY_GAP: return False
            ps=[p for d,cy in zip(COLS[ci],ys[ci]) for p in pads_at(d,cxx,cy)]
            for p in ps:
                bb=bbox(p[2])
                if bb[0] < EDGE: return False
            return minclr(prev,ps) >= TARGET
        lo=x[-1]+100; hi=x[-1]+1600
        if not ok(hi): print('WARN col',ci+1,'target not reachable at hi')
        for _ in range(45):
            mid=(lo+hi)/2
            if ok(mid): hi=mid
            else: lo=mid
        x.append(hi)
        bycol.append([p for d,cy in zip(COLS[ci],ys[ci]) for p in pads_at(d,hi,cy)])
    for ci,col in enumerate(COLS):
        bb=[bbox(p[2]) for p in bycol[ci]]
        print('c%d x=%8.2f padL=%7.2f padR=%7.2f body=%6.1f  %s'%(ci+1,x[ci],min(b[0] for b in bb),max(b[2] for b in bb),bh[ci]*2,
              ', '.join('%s@%.1f'%(d,y) for d,y in zip(col,ys[ci]))))
    for ci in range(len(bycol)-1):
        print('  c%d-c%d minclr %.2f pitch %.2f bodygap %.1f'%(ci+1,ci+2,minclr(bycol[ci],bycol[ci+1]),x[ci+1]-x[ci],(x[ci+1]-bh[ci+1])-(x[ci]+bh[ci])))
    maxx=max(bbox(p[2])[2] for p in bycol[-1])
    print('rightmost pad edge=%.2f limit=%.2f'%(maxx, 3795-27.55-6))
    plan=[]
    for ci,col in enumerate(COLS):
        for d,y in zip(col,ys[ci]):
            plan.append([d, round(x[ci],2), round(y,2), 90])
    json.dump({'plan':plan,'cols':[{'x':round(x[i],2),'members':[[d,round(y,2)] for d,y in zip(COLS[i],ys[i])],
               'padL':round(min(bbox(p[2])[0] for p in bycol[i]),2),'padR':round(max(bbox(p[2])[2] for p in bycol[i]),2),
               'bodyhalf':round(bh[i],2)} for i in range(len(COLS))]},
              open(r'D:\Document\tempPrj\74Series-CNN\tools\b06_1_work\chip_plan.json','w',encoding='utf-8'), indent=1, ensure_ascii=False)
    lines='\n'.join("  ['%s',%s,%s,%s],"%(d,xx,yy,r) for d,xx,yy,r in plan)
    js="""const TARGET='1065a48992fe514e';
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (doc.uuid !== TARGET) return { abort: 'wrong document ' + doc.uuid };
const plan = [
%s
];
const comps = await eda.pcb_PrimitiveComponent.getAll();
const byDes = {}; for (const c of comps) byDes[c.getState_Designator()] = c;
let n=0; const miss=[];
for (const [des,x,y,rot] of plan) {
  const c = byDes[des]; if (!c) { miss.push(des); continue; }
  const a = c.toAsync(); a.setState_X(x); a.setState_Y(y); a.setState_Rotation(rot); await a.done(); n++;
}
return { placed:n, missing:miss, total:plan.length };
""" % lines
    open(r'D:\Document\tempPrj\74Series-CNN\tools\b06_1_work\s10_place_chips.js','w',encoding='utf-8').write(js)
    print('wrote s10_place_chips.js')

if __name__=='__main__': main()
