#!/usr/bin/env python3
"""Fast offline solver for B08-4_FC1 stage A: 9-column U placement, 800mil uniform intra-column spacing."""
import json, re, math, sys, random
import numpy as np

BOARD='tools/B08_batch/data/B08-4_FC1_board.json'
B=json.load(open(BOARD,encoding='utf-8'))
EDGE=11.8
X0,Y0,X1,Y1=0.0,-3228.3465,3937.0079,0.0

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)

chips={}
for c in B['comps']:
    if not c['des'].startswith('U'): continue
    L,Wb=fpLW(c['fp']); cx,cy=c['x'],c['y']
    px=[]
    for p in c['pins']:
        dx,dy=p['x']-cx,p['y']-cy
        pa=p['pad']; r=max(pa[1],pa[2])/2
        px.append((-dy, dx, r, p.get('net'), p['n']))
    ex=max(abs(a)+r for a,b,r,_,_ in px)
    ey=max(abs(b)+r for a,b,r,_,_ in px)
    chips[c['des']]=dict(des=c['des'],L=L,W=Wb,ex=ex,ey=ey,bh=L/2,bw=Wb/2,pads=px)

# assignment: even columns = 4 small chips (800 spacing), odd columns = 1or2 big + small
COLS=[
 ['U9133','U9142','U9143'],              # col0: 2 big + D14
 ['U9017','U9018','U9021','U9022'],      # col1: 4x L19.8
 ['U9004','U9035','U9036'],              # col2: big + 2x W5.8
 ['U9029','U9030','U9033','U9034'],      # col3: 4x L19.8
 ['U9009','U9001','U9006'],              # col4: big + 2x PDIP16
 ['U9007','U9008','U9132','U9145'],      # col5: 2 PDIP16 + W6.6 + D14
 ['U9010','U9011','U9025'],              # col6: big + 2x W5.8
 ['U9026','U9084','U9109','U9110'],      # col7: 4x W5.8  (needs 900 spacing!)
 ['U9013','U9113','U9114'],              # col8: big + 2x W5.8
]
XS=[380.0,738.0,1095.0,1453.0,1810.0,2168.0,2525.0,2883.0,3240.0]
assert sorted(d for col in COLS for d in col)==sorted(chips), 'assignment mismatch'

V1=json.load(open('tools/B08_batch/plans/B08-4_FC1/layout_v1_failed.json',encoding='utf-8'))
stageB={k:v for k,v in V1.items() if not k.startswith('U')}

def transformed_pads(c, v):
    cx,cy=c['x'],c['y']; nx,ny=v['x'],v['y']; nrot=v.get('rot',c['rot'])
    delta=nrot-c['rot']; out=[]
    for p in c['pins']:
        dx,dy=p['x']-cx,p['y']-cy
        t=math.radians(-delta)
        rx=dx*math.cos(t)+dy*math.sin(t); ry=-dx*math.sin(t)+dy*math.cos(t)
        pa=p['pad']; r=max(pa[1],pa[2])/2
        out.append((nx+rx,ny+ry,r,p.get('net')))
    return out

fixed_pads=[]
for c in B['comps']:
    d=c['des']
    if d.startswith('J'):
        fixed_pads.extend(transformed_pads(c,{'x':c['x'],'y':c['y'],'rot':c['rot']}))
    elif d in stageB and stageB[d].get('layer')==1:
        fixed_pads.extend(transformed_pads(c,stageB[d]))
fixed_xy=np.array([[p[0],p[1]] for p in fixed_pads])
fixed_r=np.array([p[2] for p in fixed_pads])
fixed_net=[p[3] for p in fixed_pads]

# smd pads for TH-SMD check
smd_pads=[]
for c in B['comps']:
    d=c['des']
    if d in stageB and stageB[d].get('layer')==2:
        smd_pads.extend(transformed_pads(c,stageB[d]))

# Local pad arrays per column: (dx, dy_rel_to_top, r, net)
col_pads=[]
for ci,col in enumerate(COLS):
    top=0.0
    arr=[]
    for k,d in enumerate(col):
        cy=-800.0*k
        for a,b,r,net,n in chips[d]['pads']:
            arr.append((a,cy+b,r,net,d))
    col_pads.append(arr)

# shift bounds
SHIFTS=[]
for ci,col in enumerate(COLS):
    top=0.0
    lo,hi=-1e9,1e9
    for k,d in enumerate(col):
        cy=-800.0*k; ey=chips[d]['ey']
        hi=min(hi, Y1-EDGE-ey-(top+cy))
        lo=max(lo, Y0+EDGE+ey-(top+cy))
    SHIFTS.append((lo,hi))

def pair_gap(ci,cj,si,sj,xoffi=0,xoffj=0):
    A=col_pads[ci]; Bp=col_pads[cj]
    ax=np.array([[p[0]+XS[ci]+xoffi,p[1]+si,p[2]] for p in A])
    bx=np.array([[p[0]+XS[cj]+xoffj,p[1]+sj,p[2]] for p in Bp])
    dx=ax[:,0,None]-bx[None,:,0]; dy=ax[:,1,None]-bx[None,:,1]
    dist=np.sqrt(dx*dx+dy*dy)-ax[:,2,None]-bx[None,:,2]
    netsA=[p[3] for p in A]; netsB=[p[4] for p in Bp]
    # mask same-net
    for ia,na in enumerate(netsA):
        if not na: continue
        for ib,nb in enumerate(netsB):
            if na==nb: dist[ia,ib]=1e6
    return float(dist.min())

def all_gaps(shifts,xoffs,detail=False):
    res={}
    worst=(1e9,None)
    for i in range(9):
        for j in range(i+1,9):
            if XS[j]-XS[i]>500: continue  # far columns safe
            g=pair_gap(i,j,shifts[i],shifts[j],xoffs[i],xoffs[j])
            res[(i,j)]=g
            if g<worst[0]: worst=(g,(i,j))
    # vs J (col0)
    A=col_pads[0]
    ax=np.array([[p[0]+XS[0]+xoffs[0],p[1]+shifts[0],p[2]] for p in A])
    dx=ax[:,0,None]-fixed_xy[None,:,0]; dy=ax[:,1,None]-fixed_xy[None,:,1]
    dist=np.sqrt(dx*dx+dy*dy)-ax[:,2,None]-fixed_r[None,:]
    netsA=[p[3] for p in A]
    for ia,na in enumerate(netsA):
        if not na: continue
        for ib,nb in enumerate(fixed_net):
            if na==nb: dist[ia,ib]=1e6
    gj=float(dist.min())
    res[('J',)]=gj
    if gj<worst[0]: worst=(gj,('J',))
    # col8 vs LED (should be far)
    A=col_pads[8]
    ax=np.array([[p[0]+XS[8]+xoffs[8],p[1]+shifts[8],p[2]] for p in A])
    dx=ax[:,0,None]-fixed_xy[None,:,0]; dy=ax[:,1,None]-fixed_xy[None,:,1]
    dist=np.sqrt(dx*dx+dy*dy)-ax[:,2,None]-fixed_r[None,:]
    netsA=[p[3] for p in A]
    for ia,na in enumerate(netsA):
        if not na: continue
        for ib,nb in enumerate(fixed_net):
            if na==nb: dist[ia,ib]=1e6
    gl=float(dist.min())
    res[('LED',)]=gl
    if gl<worst[0]: worst=(gl,('LED',))
    return (worst[0],res) if detail else worst[0]

# center stacks vertically in their allowed range
shifts=[]
for ci,(lo,hi) in enumerate(SHIFTS):
    shifts.append((lo+hi)/2)
xoffs=[0.0]*9
print('initial gaps:'); g,res=all_gaps(shifts,xoffs,True)
for k,v in sorted(res.items(),key=lambda t:t[1])[:12]: print('  ',k,'%.2f'%v)

# optimize: coordinate descent on shifts then xoffs, maximize min gap
best=list(shifts); bestx=list(xoffs); bestg=g
random.seed(7)
for phase in range(2):
    for it in range(2500):
        cand=list(best); candx=list(bestx)
        if phase==0:
            ci=random.randrange(9)
            lo,hi=SHIFTS[ci]
            cand[ci]=max(lo,min(hi,best[ci]+random.uniform(-1,1)*40))
        else:
            ci=random.randrange(9)
            candx[ci]=bestx[ci]+random.uniform(-1,1)*12
        gg=all_gaps(cand,candx)
        if gg>bestg+1e-6:
            bestg=gg; best=cand; bestx=candx
    print('phase',phase,'best min gap %.3f'%bestg,'shifts',['%.1f'%s for s in best],'xoffs',['%.1f'%x for x in bestx])

g,res=all_gaps(best,bestx,True)
print('final min gap %.3f'%g)
for k,v in sorted(res.items(),key=lambda t:t[1])[:15]: print('  ',k,'%.2f'%v)

# body overlap / bounds / thsmd checks
def full_check(shifts,xoffs):
    # build pad list with des
    P=[]
    BODY=[]
    for ci,col in enumerate(COLS):
        xx=XS[ci]+xoffs[ci]
        for k,d in enumerate(col):
            y=-800.0*k+shifts[ci]
            for a,b,r,net,n in chips[d]['pads']:
                P.append((xx+a,y+b,r,net,d))
            c=chips[d]
            BODY.append((xx-c['bw'],y-c['bh'],xx+c['bw'],y+c['bh'],d))
    # bounds
    ob=[(d,x,y) for x,y,r,net,d in P if x-r<X0+EDGE or x+r>X1-EDGE or y-r<Y0+EDGE or y+r>Y1-EDGE]
    # body overlap
    bo=[]
    for i in range(len(BODY)):
        for j in range(i+1,len(BODY)):
            a,b=BODY[i],BODY[j]
            ox=min(a[2],b[2])-max(a[0],b[0]); oy=min(a[3],b[3])-max(a[1],b[1])
            if ox>0 and oy>0 and ox*oy>4: bo.append((a[4],b[4],ox*oy))
    # thsmd
    ts=[]
    for x,y,r,net,d in P:
        for sx,sy,sr,snet in smd_pads:
            if net and snet and net==snet: continue
            gg=math.hypot(x-sx,y-sy)-r-sr
            if gg<0: ts.append((d,"SMD",gg))
    return ob,bo,ts

ob,bo,ts=full_check(best,bestx)
print('OB',len(ob),ob[:5]); print('BO',len(bo),bo[:5]); print('THSMD',len(ts),ts[:5])

result={}
for ci,col in enumerate(COLS):
    xx=XS[ci]+bestx[ci]
    for k,d in enumerate(col):
        result[d]=dict(x=round(xx,2),y=round(-800.0*k+best[ci],2),rot=90,layer=1)
json.dump(result,open('tools/B08_batch/_work/ba4_result_u.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('saved',len(result))
