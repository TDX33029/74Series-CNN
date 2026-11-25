import json, math, sys
from collections import deque
import numpy as np

dump=json.load(open(r'D:/Document/tempPrj/74Series-CNN/tools/routing_batch/applied/B04-1_CONV1/_retry_before.json',encoding='utf-8'))
STEP=1.0
X0,X1,Y0,Y1=0.0,3937.0079,-3228.3465,0.0

def mmnorm(v): return v*1000.0/25.4 if abs(v)<10 else v

# collect pads with geometry
pads=[]
for c in dump['components']:
    for p in c.get('pads') or []:
        sh=p.get('shape') or []
        if len(sh)<3: continue
        w=mmnorm(sh[1]); h=mmnorm(sh[2]); rot=p.get('rotation') or 0
        pads.append(dict(des=c['designator'],pin=p.get('padNumber'),net=(p.get('net') or '').strip(),
                         x=p['x'],y=p['y'],kind=sh[0],w=w,h=h,rot=rot,layer=p.get('layer'),
                         w_field=p.get('width'),h_field=p.get('height')))
tracks=[]
for ln in dump['copper']['lines']:
    tracks.append((ln['startX'],ln['startY'],ln['endX'],ln['endY'],ln.get('lineWidth',10),ln.get('net'),ln.get('layer')))
vias=[(v['x'],v['y'],v.get('diameter',24)/2.0,v.get('net')) for v in dump['copper']['vias']]

def pad_dist(px,py,p):
    dx=px-p['x']; dy=py-p['y']
    if p['rot']:
        a=math.radians(-p['rot']); c,s=math.cos(a),math.sin(a)
        lx=dx*c-dy*s; ly=dx*s+dy*c
    else: lx,ly=dx,dy
    w,h=p['w'],p['h']
    if p['kind']=='RECT':
        qx=abs(lx)-w/2; qy=abs(ly)-h/2
        if qx<=0 and qy<=0: return max(qx,qy)
        return math.hypot(max(qx,0),max(qy,0))
    if p['kind']=='OVAL':
        if w>=h:
            a=(w-h)/2; t=max(-a,min(a,lx)); return math.hypot(lx-t,ly)-h/2
        a=(h-w)/2; t=max(-a,min(a,ly)); return math.hypot(lx,ly-t)-w/2
    return math.hypot(lx,ly)-max(w,h)/2

def seg_dist(px,py,x1,y1,x2,y2):
    dx,dy=x2-x1,y2-y1; l2=dx*dx+dy*dy
    if l2<1e-12: return math.hypot(px-x1,py-y1)
    t=max(0,min(1,((px-x1)*dx+(py-y1)*dy)/l2))
    return math.hypot(px-(x1+t*dx),py-(y1+t*dy))

def analyze(net,des,pin,radius=45,step=1.0):
    p=[q for q in pads if q['des']==des and q['pin']==pin][0]
    layer=p['layer']
    print('=== %s %s.%s pos=(%.1f,%.1f) size=%.1f x %.1f rot=%s layer=%s'%(net,des,pin,p['x'],p['y'],p['w'],p['h'],p['rot'],layer))
    # local obstacle report: pads/tracks/vias within radius
    for q in pads:
        if q is p: continue
        d=pad_dist(p['x'],p['y'],q)
        if d<radius: print('  OBSTACLE pad %s.%s net=%s d_edge=%.2f size=%.1fx%.1f'%(q['des'],q['pin'],q['net'],d,q['w'],q['h']))
    for (x1,y1,x2,y2,w,n,l) in tracks:
        if l!=layer and l!=12 and layer!=12: continue
        d=seg_dist(p['x'],p['y'],x1,y1,x2,y2)-w/2
        if d<radius: print('  OBSTACLE track net=%s layer=%s d_edge=%.2f w=%.1f (%.1f,%.1f)-(%.1f,%.1f)'%(n,l,d,w,x1,y1,x2,y2))
    for (x,y,r,n) in vias:
        d=math.hypot(p['x']-x,p['y']-y)-r
        if d<radius: print('  OBSTACLE via net=%s d_edge=%.2f at (%.1f,%.1f)'%(n,d,x,y))
    # fine grid reachability on this layer (single-layer, no vias)
    gx0,gx1=p['x']-radius-10,p['x']+radius+10
    gy0,gy1=p['y']-radius-10,p['y']+radius+10
    W=int((gx1-gx0)/step)+1; H=int((gy1-gy0)/step)+1
    free=np.zeros((H,W),bool)
    padm=np.zeros((H,W),bool)
    for iy in range(H):
        py=gy0+iy*step
        for ix in range(W):
            px=gx0+ix*step
            if px<X0+15 or px>X1-15 or py<Y0+15 or py>Y1-15: continue
            ok=True
            for q in pads:
                if q['layer'] not in (layer,12) and layer not in (12,): 
                    continue
                d=pad_dist(px,py,q)
                lim=11.0
                if q is p: lim=0.0
                if d<lim:
                    ok=False; break
            if ok:
                for (x1,y1,x2,y2,w,n,l) in tracks:
                    if l!=layer: continue
                    if seg_dist(px,py,x1,y1,x2,y2)< 5+w/2+6.03:
                        ok=False; break
            if ok:
                for (x,y,r,n) in vias:
                    if math.hypot(px-x,py-y)< r+5+6.03:
                        ok=False; break
            free[iy,ix]=ok
            padm[iy,ix]= pad_dist(px,py,p)<3
    # BFS from seed cells adjacent to pad (d within 11..14)
    seeds=[]
    for iy in range(H):
        for ix in range(W):
            if free[iy,ix]:
                px=gx0+ix*step; py=gy0+iy*step
                if pad_dist(px,py,p)<12.5: seeds.append((iy,ix))
    seen=np.zeros_like(free); q=deque(seeds)
    for s in seeds: seen[s]=True
    while q:
        iy,ix=q.popleft()
        for dy,dx in ((1,0),(-1,0),(0,1),(0,-1),(1,1),(1,-1),(-1,1),(-1,-1)):
            jy,jx=iy+dy,ix+dx
            if 0<=jy<H and 0<=jx<W and free[jy,jx] and not seen[jy,jx]:
                seen[jy,jx]=True; q.append((jy,jx))
    ys,xs=np.nonzero(seen)
    print('  free cells=%d seeds=%d reachable=%d'%(free.sum(),len(seeds),seen.sum()))
    if len(xs):
        print('  reachable bbox x %.1f..%.1f y %.1f..%.1f'%(gx0+xs.min()*step,gx0+xs.max()*step,gy0+ys.min()*step,gy0+ys.max()*step))
    # ascii 2-mil grid
    print('  map (# = blocked, . = free, S = reachable):')
    for iy in range(H-1,-1,-2):
        row=''
        for ix in range(0,W,2):
            if seen[iy,ix]: row+='S'
            elif free[iy,ix]: row+='.'
            else: row+='#'
        print('   %8.1f %s'%(gy0+iy*step,row))

analyze('C1_ACC21','R31034','2')
analyze('DATA1','R4004','2')
