#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b2 二次小修微型 BFS（离线）：起点=残余链自由端/孔，终点=同网主填充条目格点或已连通焊盘环点。
用法: python b06b2_micro_bfs.py <net> <label> <sx> <sy> <slay> <box>
box = x0,x1,y0,y1。终点只认：同网主填充条目内（按焊盘计数最大的条目，任一功能层）
或'已连通焊盘'环点（已连通={其填充含主条目}）。每步 seg_bad/via_bad 快速预筛+exact 复验由调用方做，
这里只产出折线路径 JSON（正交段+孔位），供 assemble 复验。
"""
import json, os, sys, math, heapq, time
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT); sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X, fills as FIL

def fix(snap):
    for c in snap['components']:
        for p in c.get('pads') or []:
            sh=p.get('shape') or []
            if len(sh)>=3 and isinstance(sh[1],(int,float)) and isinstance(sh[2],(int,float)) and min(sh[1],sh[2])<5 and max(sh[1],sh[2])>=20:
                if str(sh[0]).upper().startswith('OVAL'): p['width']=float(sh[2]); p['height']=float(sh[1])*39.3701
                else: p['width']=float(sh[1])*39.3701; p['height']=float(sh[2])

board='B06A_CONV2_b2'
snap=json.load(open('.work_route_20261205/bridge/%s_snap_now.json'%board)); fix(snap); d=X.build(snap)
fills=FIL.load('.work_route_20261205/dumps_now/%s.json'%board)
net=sys.argv[1]; label=sys.argv[2]
sx,sy,slay=float(sys.argv[3]),float(sys.argv[4]),int(sys.argv[5])
box=tuple(float(v) for v in sys.argv[6].split(','))
X0,X1,Y0,Y1=[int(v) for v in box]; S=10
def ent(n,lay,x,y): return [i for i,(nn,l,r,bb) in enumerate(fills) if nn==n and l==lay and FIL.inside([(nn,l,r,bb)],n,l,x,y)]
# 主条目（按焊盘计数）
from collections import Counter
cnt=Counter()
for c in snap['components']:
    for p in c.get('pads') or []:
        if (p.get('net') or '')!=net: continue
        x,y=float(p['x']),float(p['y'])
        for lay in (1,2,15,16,17,18):
            for i in ent(net,lay,x,y): cnt[i]+=1
main_by_layer={}
for i,c in cnt.items():
    lay=fills[i][1]
    if lay not in main_by_layer or c>main_by_layer[lay][1]: main_by_layer[lay]=(i,c)
goals={}
for lay,(mi,c) in main_by_layer.items():
    goals[lay]=set()
    for yy in range(Y0,Y1,S):
        for xx in range(X0,X1,S):
            if mi in ent(net,lay,xx,yy): goals[lay].add((xx,yy))
print('主条目层:',{k:v[0] for k,v in main_by_layer.items()},' goals:',{k:len(v) for k,v in goals.items()},flush=True)
# 快速预筛
tracks_by_layer={}
for (n,lay,ax,ay,bx,by,w) in d['tracks']: tracks_by_layer.setdefault(lay,[]).append((n,ax,ay,bx,by,w))
pads_all=d['pads']; vias_all=d['vias']
def seg_ok_fast(nnet,lay,ax,ay,bx,by):
    for (n,tx1,ty1,tx2,ty2,w) in tracks_by_layer.get(lay,()):
        if n==nnet: continue
        if max(ax,bx)<min(tx1,tx2)-20 or min(ax,bx)>max(tx1,tx2)+20: continue
        if max(ay,by)<min(ty1,ty2)-20 or min(ay,by)>max(ty1,ty2)+20: continue
        if X.seg_seg((ax,ay,bx,by),(tx1,ty1,tx2,ty2))-(6.0+w)/2.0 < X.CLR_TRK: return False
    for p in pads_all:
        if p[0]==nnet or p[1] not in (0,lay): continue
        if max(ax,bx)<p[2]-p[4]/2-20 or min(ax,bx)>p[2]+p[4]/2+20: continue
        if max(ay,by)<p[3]-p[5]/2-20 or min(ay,by)>p[3]+p[5]/2+20: continue
        if X.seg_pad_dist(p,ax,ay,bx,by,6.0) < X.CLR_PAD: return False
    for (n,vx,vy,vd) in vias_all:
        if n==nnet: continue
        if abs(vx-(ax+bx)/2)>120 or abs(vy-(ay+by)/2)>120: continue
        if X.seg_pt(ax,ay,bx,by,vx,vy)-vd/2.0-3.0 < X.CLR_VIA: return False
    ob=d.get('box') or (0,0,3937,3228)
    return min(ax,bx)>=ob[0]+14.8 and max(ax,bx)<=ob[2]-14.8 and min(ay,by)>=ob[1]+14.8 and max(ay,by)<=ob[3]-14.8
def via_ok_fast(nnet,x,y):
    r=7.875
    for (n,lay,tx1,ty1,tx2,ty2,w) in d['tracks']:
        if n==nnet: continue
        if abs(x-(tx1+tx2)/2)>abs(tx2-tx1)/2+40 or abs(y-(ty1+ty2)/2)>abs(ty2-ty1)/2+40: continue
        if X.seg_pt(tx1,ty1,tx2,ty2,x,y)-w/2.0 < r+X.CLR_VIA: return False
    for p in pads_all:
        if p[0]==nnet: continue
        if abs(p[2]-x)>p[4]/2+40 or abs(p[3]-y)>p[5]/2+40: continue
        if X.pad_dist(p,x,y) < r+X.CLR_PAD: return False
    for (n,vx,vy,vd) in vias_all:
        if n==nnet: continue
        if abs(vx-x)>60 or abs(vy-y)>60: continue
        if math.hypot(vx-x,vy-y)-vd/2.0 < r+X.CLR_VIA: return False
    for (n,hx,hy,hd) in d['holes']:
        if math.hypot(hx-x,hy-y)-(hd+11.811)/2.0 < X.CLR_HOLE: return False
    ob=d.get('box') or (0,0,3937,3228)
    return x>=ob[0]+20 and y>=ob[1]+20 and x<=ob[2]-20 and y<=ob[3]-20

# 已连通焊盘环点终点（十 mil 网格吸附）
LAYERS=[1,2,15,16,17,18]
conn_goals={}
for lay in LAYERS: conn_goals[lay]=set()
_mains={fills[i][0]:fills[i][1] for i in []}
for c in snap['components']:
    for p in c.get('pads') or []:
        if (p.get('net') or '')!=net: continue
        x,y=float(p['x']),float(p['y'])
        lays=(1,2,15,16,17,18) if int(p.get('layer') or 0)==12 else (int(p['layer']),)
        hit=False
        for lay in lays:
            mi=main_by_layer.get(lay,(None,))[0]
            if mi is not None and mi in ent(net,lay,x,y): hit=True; break
        if not hit: continue
        gx,gy=int(round(x/10)*10),int(round(y/10)*10)
        for lay in LAYERS:
            if X0<=gx<X1 and Y0<=gy<Y1: conn_goals[lay].add((gx,gy))
for lay in LAYERS: goals.setdefault(lay,set()).update(conn_goals[lay])
print('conn_goals:',{k:len(v) for k,v in conn_goals.items()},flush=True)

sx10,sy10=int(round(sx/10)*10),int(round(sy/10)*10)
dist={}; prev={}; pq=[]
START_LAYERS=[int(os.environ['SLAY'])] if os.environ.get('SLAY') else LAYERS
for lay in START_LAYERS: dist[(lay,sx10,sy10)]=0; heapq.heappush(pq,(0,(lay,sx10,sy10)))
vc={}; sc={}
def viaok(x,y):
    if (x,y) not in vc: vc[(x,y)]=via_ok_fast(net,x,y)
    return vc[(x,y)]
def segok(lay,x1,y1,x2,y2):
    k=(lay,x1,y1,x2,y2)
    if k not in sc: sc[k]=seg_ok_fast(net,lay,x1,y1,x2,y2)
    return sc[k]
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
    for dx,dy in ((10,0),(-10,0),(0,10),(0,-10)):
        nx,ny=x+dx,y+dy
        if not (X0<=nx<X1 and Y0<=ny<Y1): continue
        if not segok(lay,x,y,nx,ny): continue
        v=(lay,nx,ny)
        if dist.get(v,1e9)>du+1: dist[v]=du+1; prev[v]=u; heapq.heappush(pq,(du+1,v))
print('found',found,'t=%.1fs'%(time.time()-t0),flush=True)
if not found: sys.exit(2)
path=[]; u=found
while u is not None: path.append(u); u=prev.get(u)
path.reverse()
runs=[]; vias=[]
for k in range(1,len(path)):
    l1,x1,y1=path[k-1]; l2,x2,y2=path[k]
    if l1!=l2: vias.append((x1,y1)); continue
    dn='E' if x2>x1 else 'W' if x2<x1 else 'S' if y2>y1 else 'N'
    if runs and runs[-1][0]==l1 and runs[-1][3]==x1 and runs[-1][4]==y1 and runs[-1][5]==dn:
        r=runs[-1]; runs[-1]=(r[0],r[1],r[2],x2,y2,dn)
    else: runs.append((l1,x1,y1,x2,y2,dn))
# 起点注水：第一段 prepend (sx,sy)->首点（若起点不在栅格上）
bad=[]
for r in runs:
    bb=X.seg_bad(d,net,r[0],r[1],r[2],r[3],r[4],6.0)
    if bb: bad.append((r,bb[:2]))
for (vx,vy) in vias:
    bb=[t for t in X.via_bad(d,net,vx,vy) if not (t[0]=='hole' and abs(t[2]+11.81)<0.1)]
    if bb: bad.append((('via',vx,vy),bb[:2]))
out='.work_route_20261205/bridge/%s_micro_%s.json'%(board,label)
json.dump({'net':net,'start':[sx,sy],'slay':slay,'runs':runs,'vias':vias,'bad':bad},open(out,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('saved',out,'runs',len(runs),'vias',len(vias),'bad',len(bad))
for r in runs[:12]: print('  L%d (%d,%d)->(%d,%d)'%(r[0],r[1],r[2],r[3],r[4]))
