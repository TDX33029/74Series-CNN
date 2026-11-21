#!/usr/bin/env python3
"""Fast offline solver for B08-4_FC1 stage A: 9-column U placement with per-pair y spacing."""
import json, re, math, sys, random
import numpy as np

BOARD=sys.argv[1] if len(sys.argv)>1 else 'tools/B08_batch/data/B08-4_FC1_board.json'
B=json.load(open(BOARD,encoding='utf-8'))
EDGE=11.8
X0,Y0,X1,Y1=0.0,-3228.3465,3937.0079,0.0
GAP=float(sys.argv[2]) if len(sys.argv)>2 else 6.0   # target same-layer pad gap

def fpLW(fp):
    m=re.search(r'L([\d.]+)-W([\d.]+)',fp or '')
    return (float(m.group(1))*1000/25.4,float(m.group(2))*1000/25.4) if m else (None,None)
chips={}
for c in B['comps']:
    if not c['des'].startswith('U'): continue
    L,Wb=fpLW(c['fp']); cx,cy=c['x'],c['y']
    px=[]
    for p in c['pins']:
        dx,dy=p['x']-cx,p['y']-cy; pa=p['pad']; r=max(pa[1],pa[2])/2
        px.append((-dy, dx, r, p.get('net'), p['n']))
    ex=max(abs(a)+r for a,b,r,_,_ in px); ey=max(abs(b)+r for a,b,r,_,_ in px)
    chips[c['des']]=dict(des=c['des'],L=L,W=Wb,ex=ex,ey=ey,bh=L/2,bw=Wb/2,pads=px)

COLS=[
 ['U9133','U9142','U9143'],
 ['U9017','U9018','U9021','U9022'],
 ['U9004','U9035','U9036'],
 ['U9029','U9030','U9033','U9034'],
 ['U9009','U9001','U9006'],
 ['U9007','U9008','U9132','U9145'],
 ['U9010','U9011','U9025'],
 ['U9026','U9084','U9109','U9110'],
 ['U9013','U9113','U9114'],
]
XS=[380.0,738.0,1095.0,1453.0,1810.0,2168.0,2525.0,2883.0,3240.0]
if len(sys.argv)>3:
    XS=[float(v) for v in sys.argv[3].split(',')]
assert sorted(d for col in COLS for d in col)==sorted(chips)

V1=json.load(open('tools/B08_batch/plans/B08-4_FC1/layout_v1_failed.json',encoding='utf-8'))
stageB={k:v for k,v in V1.items() if not k.startswith('U')}
if len(sys.argv)>4:
    # shift stage B Q/R/RP x by given delta
    dx=float(sys.argv[4])
    for k,v in stageB.items():
        if k.startswith(('Q','R')) and k!='LEDP1':
            v['x']=round(v['x']+dx,2)

def transformed_pads(c,v):
    cx,cy=c['x'],c['y']; nx,ny=v['x'],v['y']; delta=v.get('rot',c['rot'])-c['rot']; out=[]
    for p in c['pins']:
        dx0,dy0=p['x']-cx,p['y']-cy; t=math.radians(-delta)
        rx=dx0*math.cos(t)+dy0*math.sin(t); ry=-dx0*math.sin(t)+dy0*math.cos(t)
        pa=p['pad']; r=max(pa[1],pa[2])/2
        out.append((nx+rx,ny+ry,r,p.get('net')))
    return out
fixed_pads=[]
for c in B['comps']:
    d=c['des']
    if d.startswith('J'): fixed_pads.extend(transformed_pads(c,{'x':c['x'],'y':c['y'],'rot':c['rot']}))
    elif d in stageB and stageB[d].get('layer')==1: fixed_pads.extend(transformed_pads(c,stageB[d]))
fx=np.array([[p[0],p[1]] for p in fixed_pads]); fr=np.array([p[2] for p in fixed_pads]); fnet=[p[3] for p in fixed_pads]
smd_pads=[]
for c in B['comps']:
    if c['des'] in stageB and stageB[c['des']].get('layer')==2:
        smd_pads.extend(transformed_pads(c,stageB[c['des']]))

def minsep(d1,d2):
    a,b=chips[d1],chips[d2]
    return max(a['ey']+b['ey']+GAP, a['bh']+b['bh']+1.0)

# per-column chip y offsets from top
col_off=[]; col_arr=[]; SHIFTS=[]
for ci,col in enumerate(COLS):
    offs=[0.0]
    for i in range(1,len(col)): offs.append(offs[-1]-minsep(col[i-1],col[i]))
    arr=[]
    for k,d in enumerate(col):
        for a,b,r,net,n in chips[d]['pads']:
            arr.append((a,offs[k]+b,r,net,d))
    col_off.append(offs); col_arr.append(arr)
    # bounds: top center = t (shift). chip k center = t+offs[k]
    lo,hi=-1e9,1e9
    for k,d in enumerate(col):
        ey=chips[d]['ey']
        hi=min(hi, Y1-EDGE-ey-offs[k])
        lo=max(lo, Y0+EDGE+ey-offs[k])
    SHIFTS.append((lo,hi))

def mask_same(A,B,dist):
    for ia,na in enumerate(A):
        if not na: continue
        for ib,nb in enumerate(B):
            if na==nb: dist[ia,ib]=1e6

def pair_gap(ci,cj,si,sj,xi=0.0,xj=0.0):
    A=col_arr[ci]; Bp=col_arr[cj]
    ax=np.array([[p[0]+XS[ci]+xi,p[1]+si,p[2]] for p in A])
    bx=np.array([[p[0]+XS[cj]+xj,p[1]+sj,p[2]] for p in Bp])
    dx=ax[:,0,None]-bx[None,:,0]; dy=ax[:,1,None]-bx[None,:,1]
    dist=np.sqrt(dx*dx+dy*dy)-ax[:,2,None]-bx[None,:,2]
    mask_same([p[3] for p in A],[p[3] for p in Bp],dist)
    return float(dist.min())

def col_fixed_gap(ci,s,xi=0.0):
    A=col_arr[ci]
    ax=np.array([[p[0]+XS[ci]+xi,p[1]+s,p[2]] for p in A])
    dx=ax[:,0,None]-fx[None,:,0]; dy=ax[:,1,None]-fx[None,:,1]
    dist=np.sqrt(dx*dx+dy*dy)-ax[:,2,None]-fr[None,:]
    mask_same([p[3] for p in A],fnet,dist)
    return float(dist.min())

def all_gaps(S,X,detail=False):
    worst=(1e9,None); res={}
    for i in range(9):
        for j in range(i+1,9):
            if XS[j]-XS[i]>500: continue
            g=pair_gap(i,j,S[i],S[j],X[i],X[j]); res[(i,j)]=g
            if g<worst[0]: worst=(g,(i,j))
    for ci in [0,8]:
        g=col_fixed_gap(ci,S[ci],X[ci]); res[('fixed%d'%ci,)]=g
        if g<worst[0]: worst=(g,('fixed%d'%ci,))
    return (worst[0],res) if detail else worst[0]

S=[(lo+hi)/2 for lo,hi in SHIFTS]; X=[0.0]*9
g,res=all_gaps(S,X,True)
print('GAP target',GAP,'XS',XS)
print('init %.2f'%g, sorted([(round(v,1),k) for k,v in res.items()])[:8])
random.seed(11)
best=list(S); bestx=list(X); bestg=g
for phase in range(3):
    for it in range(1500):
        cand=list(best); candx=list(bestx)
        if phase<2:
            ci=random.randrange(9); lo,hi=SHIFTS[ci]
            cand[ci]=max(lo,min(hi,best[ci]+random.uniform(-1,1)*60))
        else:
            ci=random.randrange(9)
            candx[ci]=bestx[ci]+random.uniform(-1,1)*15
        gg=all_gaps(cand,candx)
        if gg>bestg+1e-6: bestg=gg; best=cand; bestx=candx
    print('phase',phase,'best %.3f'%bestg)

g,res=all_gaps(best,bestx,True)
print('FINAL min %.3f'%g, sorted([(round(v,1),k) for k,v in res.items()])[:10])
print('S',['%.1f'%s for s in best]); print('X',['%.1f'%x for x in bestx])
# checks
P=[]; BODY=[]
for ci,col in enumerate(COLS):
    xx=XS[ci]+bestx[ci]
    for k,d in enumerate(col):
        y=best[ci]+col_off[ci][k]
        for a,b,r,net,n in chips[d]['pads']: P.append((xx+a,y+b,r,net,d))
        c=chips[d]; BODY.append((xx-c['bw'],y-c['bh'],xx+c['bw'],y+c['bh'],d))
ob=[(d,x,y) for x,y,r,net,d in P if x-r<X0+EDGE or x+r>X1-EDGE or y-r<Y0+EDGE or y+r>Y1-EDGE]
bo=[]
for i in range(len(BODY)):
    for j in range(i+1,len(BODY)):
        a,b=BODY[i],BODY[j]
        ox=min(a[2],b[2])-max(a[0],b[0]); oy=min(a[3],b[3])-max(a[1],b[1])
        if ox>0 and oy>0 and ox*oy>4: bo.append((a[4],b[4],round(ox*oy,1)))
ts=[]
for x,y,r,net,d in P:
    for sx,sy,sr,snet in smd_pads:
        if net and snet and net==snet: continue
        gg=math.hypot(x-sx,y-sy)-r-sr
        if gg<0: ts.append((d,round(gg,1)))
print('OB',len(ob),ob[:5]); print('BO',len(bo),bo[:5]); print('THSMD',len(ts),ts[:5])
result={}
for ci,col in enumerate(COLS):
    xx=XS[ci]+bestx[ci]
    for k,d in enumerate(col):
        result[d]=dict(x=round(xx,2),y=round(best[ci]+col_off[k],2),rot=90,layer=1)
outf=sys.argv[5] if len(sys.argv)>5 else 'tools/B08_batch/_work/ba4_result_u.json'
json.dump(result,open(outf,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('saved',outf,len(result))
