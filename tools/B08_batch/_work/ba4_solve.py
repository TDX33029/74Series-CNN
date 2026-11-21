#!/usr/bin/env python3
"""Offline solver for B08-4_FC1 stage A: 9-column U placement satisfying strict_check_all."""
import json, re, math, sys, random

BOARD='tools/B08_batch/data/B08-4_FC1_board.json'
B=json.load(open(BOARD,encoding='utf-8'))
EDGE=11.8
X0,Yt,W,H=0.0,0.0,3937.0079,3228.3465
X1=X0+W; Y0=-H; Y1=0.0

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)

# Build chip geometry under rot=90 (delta=90 from original rot=0)
chips={}
for c in B['comps']:
    if not c['des'].startswith('U'): continue
    L,Wb=fpLW(c['fp'])
    cx,cy=c['x'],c['y']
    px=[]  # (offset_x, offset_y, r, net, pinnum)
    for p in c['pins']:
        dx,dy=p['x']-cx,p['y']-cy
        pa=p['pad']; r=max(pa[1],pa[2])/2
        # rotate(dx,dy,-90) = (-dy, dx)
        px.append((-dy, dx, r, p.get('net'), p['n']))
    ex=max(abs(a)+r for a,b,r,_,_ in px)   # pad half width in x
    ey=max(abs(b)+r for a,b,r,_,_ in px)   # pad half height in y
    chips[c['des']]=dict(des=c['des'],L=L,W=Wb,ex=ex,ey=ey,bh=L/2,bw=Wb/2,pads=px)

# Column assignment (big spread across odd columns)
COLS=[
 ['U9133','U9142','U9035'],
 ['U9017','U9018','U9021','U9022'],
 ['U9004','U9036','U9011'],
 ['U9029','U9030','U9033','U9034'],
 ['U9009','U9001','U9006'],
 ['U9025','U9026','U9084','U9109'],
 ['U9010','U9007','U9008'],
 ['U9110','U9113','U9114','U9145'],
 ['U9013','U9132','U9143'],
]
XS=[380.0,738.0,1095.0,1453.0,1810.0,2168.0,2525.0,2883.0,3240.0]

assert sorted(d for col in COLS for d in col)==sorted(chips), 'assignment mismatch'

# Fixed objects: J pads and LED pads (in board original coords, but LED will be placed by stage B)
# Use v1 stage-B LED positions from existing layout
V1=json.load(open('tools/B08_batch/plans/B08-4_FC1/layout_v1_failed.json',encoding='utf-8'))
stageB={k:v for k,v in V1.items() if not k.startswith('U')}

# compute fixed pad list: J (orig) and LED (stage B placed) and Q/R/RP (stage B)
def transformed_pads(c, v):
    cx,cy=c['x'],c['y']; nx,ny=v['x'],v['y']; nrot=v.get('rot',c['rot'])
    delta=nrot-c['rot']
    out=[]
    for p in c['pins']:
        dx,dy=p['x']-cx,p['y']-cy
        prot=float(p.get('rot',p.get('rotation',0)))
        if abs(delta)>0.01:
            t=math.radians(-delta)
            rx=dx*math.cos(t)+dy*math.sin(t)
            ry=-dx*math.sin(t)+dy*math.cos(t)
        else: rx,ry=dx,dy
        pa=p['pad']; r=max(pa[1],pa[2])/2
        out.append((nx+rx,ny+ry,r,p.get('net'),p['n']))
    return out

fixed_pads=[]  # (x,y,r,net,des) layer1
for c in B['comps']:
    d=c['des']
    if d.startswith('J'):
        for x,y,r,net,n in transformed_pads(c,{'x':c['x'],'y':c['y'],'rot':c['rot']}):
            fixed_pads.append((x,y,r,net,d))
    elif d in stageB and stageB[d].get('layer')==1:
        v=stageB[d]
        for x,y,r,net,n in transformed_pads(c,v):
            fixed_pads.append((x,y,r,net,d))
print('fixed layer1 pads:',len(fixed_pads))

# smd pads layer2 (Q/R/RP) for TH-SMD check
smd_pads=[]
for c in B['comps']:
    d=c['des']
    if d in stageB and stageB[d].get('layer')==2:
        for x,y,r,net,n in transformed_pads(c,stageB[d]):
            smd_pads.append((x,y,r,net,d))
print('smd layer2 pads:',len(smd_pads))

# chip pad positions function
def chip_pads(des,x,y):
    return [(x+a,y+b,r,net,n) for a,b,r,net,n in chips[des]['pads']]

# within-column minimal spacing
def minsep(d1,d2,gap=6.0,bgap=1.0):
    a,b=chips[d1],chips[d2]
    return max(a['ey']+b['ey']+gap, a['bh']+b['bh']+bgap)

# initial y positions per column: stack with top at max, then center stack
ypos={}
colinfo=[]
for ci,col in enumerate(COLS):
    ys=[0.0]*len(col)
    seps=[minsep(col[i],col[i+1]) for i in range(len(col)-1)]
    stack=sum(seps)
    # center limits: top center <= Y1-EDGE-ey_top ; bottom center >= Y0+EDGE+ey_bot
    ymax=Y1-EDGE-chips[col[0]]['ey']
    ymin=Y0+EDGE+chips[col[-1]]['ey']
    # place top such that stack centered in [ymin,ymax]
    top=(ymax+ymin+stack)/2
    if top>ymax: top=ymax
    ys[0]=top
    for i in range(1,len(col)):
        ys[i]=ys[i-1]-seps[i-1]
    for d,y in zip(col,ys): ypos[d]=y
    colinfo.append(dict(x=XS[ci],chips=col,ys=ys,seps=seps,ymin=ymin,ymax=ymax,shiftlo=ymin-(ymin+stack)/2 if False else 0))

# compute per-column shift range (keep all pads in bounds)
def shift_range(ci):
    col=COLS[ci]; ys=colinfo[ci]['ys']
    lo=-1e9; hi=1e9
    for d,y in zip(col,ys):
        ey=chips[d]['ey']
        # y+s + ey <= Y1-EDGE  -> s <= Y1-EDGE-ey-y
        hi=min(hi, Y1-EDGE-ey-y)
        # y+s - ey >= Y0+EDGE -> s >= Y0+EDGE+ey-y
        lo=max(lo, Y0+EDGE+ey-y)
    return lo,hi

SHIFTS=[shift_range(ci) for ci in range(9)]
print('shift ranges:')
for ci,(lo,hi) in enumerate(SHIFTS): print(' col%d x=%.0f  [%.1f, %.1f]'%(ci,XS[ci],lo,hi))

# objective: min same-layer pad gap among U-U cross-column, U-fixed, and bounds
def all_upads(shifts,xoffs=None):
    pads=[]
    for ci,col in enumerate(COLS):
        s=shifts[ci]
        xx=XS[ci]+(xoffs[ci] if xoffs else 0)
        for d,y0 in zip(col,colinfo[ci]['ys']):
            pads.extend([(p[0]+(xx-XS[ci]),p[1]+s,p[2],p[3],d) for p in chip_pads(d,xx,y0+s)])
    return pads

def min_gap(shifts,xoffs=None,verbose=False):
    pads=all_upads(shifts,xoffs)
    ming=1e9; worst=None
    # U vs U (different chips)
    for i in range(len(pads)):
        x1,y1,r1,n1,d1=pads[i]
        for j in range(i+1,len(pads)):
            x2,y2,r2,n2,d2=pads[j]
            if d1==d2: continue
            if n1 and n2 and n1==n2: continue
            g=math.hypot(x1-x2,y1-y2)-r1-r2
            if g<ming: ming=g; worst=(d1,d2,x1,y1,x2,y2,n1,n2)
    # U vs fixed
    for x1,y1,r1,n1,d1 in pads:
        for x2,y2,r2,n2,d2 in fixed_pads:
            if n1 and n2 and n1==n2: continue
            g=math.hypot(x1-x2,y1-y2)-r1-r2
            if g<ming: ming=g; worst=(d1,d2,x1,y1,x2,y2,n1,n2)
    if verbose: print('  min gap %.3f worst %s'%(ming,worst))
    return ming,worst

s0=[0.0]*9
print('initial min gap:'); min_gap(s0,verbose=True)

# optimize shifts by coordinate descent + random search
best=list(s0); bestg,_=min_gap(best)
random.seed(42)
for it in range(4000):
    cand=list(best)
    # perturb 1-2 columns
    k=random.choice([1,1,1,2])
    for _ in range(k):
        ci=random.randrange(9)
        lo,hi=SHIFTS[ci]
        span=hi-lo
        cand[ci]=best[ci]+random.uniform(-1,1)*min(30,span*0.5)
        cand[ci]=max(lo,min(hi,cand[ci]))
    g,_=min_gap(cand)
    if g>bestg:
        bestg=g; best=cand
print('optimized shift min gap:'); min_gap(best,verbose=True)
print('shifts:',['%.2f'%s for s in best])

# Now try column x optimization too
bestx=[0.0]*9
def obj(shifts,xoffs):
    return min_gap(shifts,xoffs)[0]
bg,_=obj(best,bestx)
for it in range(3000):
    candx=list(bestx); cands=list(best)
    ci=random.randrange(9)
    candx[ci]+=random.uniform(-8,8)
    # also shift this column y
    lo,hi=SHIFTS[ci]
    cands[ci]=max(lo,min(hi,cands[ci]+random.uniform(-10,10)))
    g,_=obj(cands,candx)
    if g>bg:
        bg=g; bestx=candx; best=cands
print('with x opt min gap:'); min_gap(best,bestx,verbose=True)
print('xoffs:',['%.2f'%x for x in bestx])

# body overlap check function
def body_overlap(shifts,xoffs=None):
    bl=[]
    for ci,col in enumerate(COLS):
        xx=XS[ci]+(xoffs[ci] if xoffs else 0)
        for d,y0 in zip(col,colinfo[ci]['ys']):
            y=y0+shifts[ci]; c=chips[d]
            bl.append((xx-c['bw'],y-c['bh'],xx+c['bw'],y+c['bh'],d))
    res=[]
    for i in range(len(bl)):
        for j in range(i+1,len(bl)):
            a,b=bl[i],bl[j]
            ox=min(a[2],b[2])-max(a[0],b[0]); oy=min(a[3],b[3])-max(a[1],b[1])
            if ox>0 and oy>0 and ox*oy>4: res.append((a[4],b[4],ox*oy))
    return res
bo=body_overlap(best,bestx)
print('body overlaps:',bo[:10],'count',len(bo))

# bounds check
def bounds_ok(shifts,xoffs=None):
    pads=all_upads(shifts,xoffs)
    bad=[]
    for x,y,r,net,d in pads:
        if x-r<X0+EDGE or x+r>X1-EDGE or y-r<Y0+EDGE or y+r>Y1-EDGE:
            bad.append((d,x,y,r))
    return bad
bb=bounds_ok(best,bestx)
print('out of bounds:',bb[:10],'count',len(bb))

# TH-SMD check
def thsmd(shifts,xoffs=None):
    pads=all_upads(shifts,xoffs)
    bad=[]
    for x,y,r,net,d in pads:
        for sx,sy,sr,snet,sd in smd_pads:
            if net and snet and net==snet: continue
            g=math.hypot(x-sx,y-sy)-r-sr
            if g<0: bad.append((d,sd,g))
    return bad
tb=thsmd(best,bestx)
print('TH-SMD real overlap:',tb[:10],'count',len(tb))

# save result
result={}
for ci,col in enumerate(COLS):
    xx=XS[ci]+bestx[ci]
    for d,y0 in zip(col,colinfo[ci]['ys']):
        result[d]=dict(x=round(xx,2),y=round(y0+best[ci],2),rot=90,layer=1)
json.dump(result,open('tools/B08_batch/_work/ba4_result_u.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('saved',len(result),'U positions')
