#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b2 5076 链 45 度收口（离线，串行入模在 fix4 已写铜之上）：
起点 = 链内既有孔 (1510,1840)，L1/L15 同层出发（孔心压两层线）；
终点 = GND 现行主填充条目格点（141@L15 / 241@L17 / 62@L1，按焊盘计数）。
只规划、不写板，结果落 B06A_CONV2_b2_tail.json。
"""
import json, os, sys, math, heapq, time
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT); sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X, fills as FIL
from collections import Counter

def fix(snap):
    for c in snap['components']:
        for p in c.get('pads') or []:
            sh=p.get('shape') or []
            if len(sh)>=3 and isinstance(sh[1],(int,float)) and isinstance(sh[2],(int,float)) and min(sh[1],sh[2])<5 and max(sh[1],sh[2])>=20:
                if str(sh[0]).upper().startswith('OVAL'): p['width']=float(sh[2]); p['height']=float(sh[1])*39.3701
                else: p['width']=float(sh[1])*39.3701; p['height']=float(sh[2])

snap=json.load(open('.work_route_20261205/bridge/B06A_CONV2_b2_snap_now.json')); fix(snap)
d=X.build(snap)
fills=FIL.load('.work_route_20261205/dumps_now/B06A_CONV2_b2.json')
def ent(net,lay,x,y): return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],net,l,x,y)]
net='GND'; BOX=tuple(float(v) for v in os.environ.get('BOX','400,1600,1600,2600').split(',')); X0,X1,Y0,Y1=[int(v) for v in BOX]; S=10
cnt=Counter()
for c in snap['components']:
    for p in c.get('pads') or []:
        if (p.get('net') or '')!=net: continue
        x,y=float(p['x']),float(p['y'])
        for lay in (1,15,17):
            for i in ent(net,lay,x,y): cnt[i]+=1
bylay={}
for i,c in cnt.items():
    lay=fills[i][1]
    if lay not in bylay or c>bylay[lay][1]: bylay[lay]=(i,c)
print('bylay:',bylay,flush=True)
goals={lay:set() for lay in (1,2,15,16,17,18)}
for lay,(mi,c) in bylay.items():
    for yy in range(Y0,Y1,S):
        for xx in range(X0,X1,S):
            if mi in ent(net,lay,xx,yy): goals[lay].add((xx,yy))
print('goals:',{k:len(v) for k,v in goals.items()},flush=True)
tracks_by_layer={}
for (n,lay,ax,ay,bx,by,w) in d['tracks']: tracks_by_layer.setdefault(lay,[]).append((n,ax,ay,bx,by,w))
pads_all=d['pads']; vias_all=d['vias']; holes_all=d['holes']; ob=d.get('box') or (0,0,3937,3228)
def seg_ok_fast(lay,ax,ay,bx,by):
    for (n,tx1,ty1,tx2,ty2,w) in tracks_by_layer.get(lay,()):
        if n==net: continue
        if max(ax,bx)<min(tx1,tx2)-20 or min(ax,bx)>max(tx1,tx2)+20: continue
        if max(ay,by)<min(ty1,ty2)-20 or min(ay,by)>max(ty1,ty2)+20: continue
        if X.seg_seg((ax,ay,bx,by),(tx1,ty1,tx2,ty2))-(6.0+w)/2.0 < X.CLR_TRK: return False
    for p in pads_all:
        if p[0]==net or p[1] not in (0,lay): continue
        if max(ax,bx)<p[2]-p[4]/2-20 or min(ax,bx)>p[2]+p[4]/2+20: continue
        if max(ay,by)<p[3]-p[5]/2-20 or min(ay,by)>p[3]+p[5]/2+20: continue
        if X.seg_pad_dist(p,ax,ay,bx,by,6.0) < X.CLR_PAD: return False
    for (n,vx,vy,vd) in vias_all:
        if n==net: continue
        if abs(vx-(ax+bx)/2)>120 or abs(vy-(ay+by)/2)>120: continue
        if X.seg_pt(ax,ay,bx,by,vx,vy)-vd/2.0-3.0 < X.CLR_VIA: return False
    return min(ax,bx)>=ob[0]+14.8 and max(ax,bx)<=ob[2]-14.8 and min(ay,by)>=ob[1]+14.8 and max(ay,by)<=ob[3]-14.8
def via_ok_fast(x,y):
    r=7.875
    for (n,lay,tx1,ty1,tx2,ty2,w) in d['tracks']:
        if n==net: continue
        if abs(x-(tx1+tx2)/2)>abs(tx2-tx1)/2+40 or abs(y-(ty1+ty2)/2)>abs(ty2-ty1)/2+40: continue
        if X.seg_pt(tx1,ty1,tx2,ty2,x,y)-w/2.0 < r+X.CLR_VIA: return False
    for p in pads_all:
        if p[0]==net: continue
        if abs(p[2]-x)>p[4]/2+40 or abs(p[3]-y)>p[5]/2+40: continue
        if X.pad_dist(p,x,y) < r+X.CLR_PAD: return False
    for (n,vx,vy,vd) in vias_all:
        if n==net: continue
        if abs(vx-x)>60 or abs(vy-y)>60: continue
        if math.hypot(vx-x,vy-y)-vd/2.0 < r+X.CLR_VIA: return False
    for (n,hx,hy,hd) in holes_all:
        if math.hypot(hx-x,hy-y)-(hd+11.811)/2.0 < X.CLR_HOLE: return False
    return x>=ob[0]+20 and y>=ob[1]+20 and x<=ob[2]-20 and y<=ob[3]-20
LAYERS=[1,2,15,16,17,18]
sx,sy=float(os.environ.get('SX','850')),float(os.environ.get('SY','1970')); sx10,sy10=int(round(sx/10)*10),int(round(sy/10)*10)
dist={}; prev={}; pq=[]
for lay in [int(os.environ.get('SLAY','1'))]:
    dist[(lay,sx10,sy10)]=0; heapq.heappush(pq,(0,(lay,sx10,sy10)))
vc={}; sc={}
def viaok(x,y):
    if (x,y) not in vc: vc[(x,y)]=via_ok_fast(x,y)
    return vc[(x,y)]
def segok(lay,x1,y1,x2,y2):
    k=(lay,x1,y1,x2,y2)
    if k not in sc: sc[k]=seg_ok_fast(lay,x1,y1,x2,y2)
    return sc[k]
DIRS=[(10,0),(-10,0),(0,10),(0,-10),(10,10),(10,-10),(-10,10),(-10,-10)]
found=None; t0=time.time()
while pq:
    du,u=heapq.heappop(pq)
    if du!=dist[u]: continue
    lay,x,y=u
    if (x,y) in goals.get(lay,()) and math.hypot(x-sx10,y-sy10)>40: found=u; break
    if viaok(x,y):
        for l2 in LAYERS:
            if l2==lay: continue
            v=(l2,x,y)
            if dist.get(v,1e9)>du+1: dist[v]=du+1; prev[v]=u; heapq.heappush(pq,(du+1,v))
    for dx,dy in DIRS:
        nx,ny=x+dx,y+dy
        if not (X0<=nx<X1 and Y0<=ny<Y1): continue
        cost=1.0 if (dx==0 or dy==0) else 1.414
        if not segok(lay,x,y,nx,ny): continue
        v=(lay,nx,ny)
        if dist.get(v,1e9)>du+cost: dist[v]=du+cost; prev[v]=u; heapq.heappush(pq,(du+cost,v))
print('found',found,'t=%.1fs'%(time.time()-t0),flush=True)
if not found: sys.exit(2)
path=[]; u=found
while u is not None: path.append(u); u=prev.get(u)
path.reverse()
runs=[]; vias_out=[]
for k in range(1,len(path)):
    l1,x1,y1=path[k-1]; l2,x2,y2=path[k]
    if l1!=l2: vias_out.append((x1,y1)); continue
    dn=(x2-x1)//10,(y2-y1)//10
    if runs and runs[-1][0]==l1 and runs[-1][3]==x1 and runs[-1][4]==y1 and runs[-1][5]==dn:
        r=runs[-1]; runs[-1]=(r[0],r[1],r[2],x2,y2,dn)
    else: runs.append((l1,x1,y1,x2,y2,dn))
def seg_ok_exact(lay,ax,ay,bx,by):
    return not X.seg_bad(d,net,lay,ax,ay,bx,by,6.0)
changed=True
while changed and len(runs)>=2:
    changed=False
    for i in range(len(runs)-1):
        a,b=runs[i],runs[i+1]
        if a[0]!=b[0]: continue
        if not (a[3]==b[1] and a[4]==b[2]): continue
        if seg_ok_exact(a[0],a[1],a[2],b[3],b[4]):
            runs=runs[:i]+[(a[0],a[1],a[2],b[3],b[4],(0,0))]+runs[i+2:]; changed=True; break
bad=[]
for r in runs:
    bb=X.seg_bad(d,net,r[0],r[1],r[2],r[3],r[4],6.0)
    if bb: bad.append((r,bb[:2]))
for (vx,vy) in vias_out:
    bb=[t for t in X.via_bad(d,net,vx,vy) if not (t[0]=='hole' and abs(t[2]+11.811)<0.1)]
    if bb: bad.append((('via',vx,vy),bb[:2]))
out='.work_route_20261205/bridge/B06A_CONV2_b2_tail.json'
json.dump({'net':net,'start':[sx,sy],'runs':[(r[0],r[1],r[2],r[3],r[4]) for r in runs],'vias':vias_out,'bad':bad},open(out,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('saved',out,'runs',len(runs),'vias',len(vias_out),'bad',len(bad))
for r in runs: print('  L%d (%s,%s)->(%s,%s)'%(r[0],r[1],r[2],r[3],r[4]))
