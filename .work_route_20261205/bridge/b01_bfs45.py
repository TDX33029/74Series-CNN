#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01_SUPERVISOR 45 度逐簇桥规划（离线，删后模型串行入模）。
模型 = B01_SUPERVISOR_model_del.json（已删 18 电源点名对象）；终点 = 同网主填充条目格点
或已连通焊盘环点（主条目按焊盘计数、六层口径）。逐个未连对象独立规划，规划完即加入模型。
用法: python b01_bfs45.py <net> <label> <sx> <sy> <slay> <box>
box = x0,x1,y0,y1（负 Y 坐标系，原样使用）。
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

model=json.load(open('.work_route_20261205/bridge/B01_SUPERVISOR_model_del.json')); fix(model)
base=X.build(model)
fills=FIL.load('.work_route_20261205/dumps_now/B01_SUPERVISOR.json')
def ent(net,lay,x,y): return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],net,l,x,y)]
# 已入模的新铜（前序簇）增量文件：如存在 B01_SUPERVISOR_added.json 则叠加
added_file='.work_route_20261205/bridge/B01_SUPERVISOR_added.json'
new_tracks=[]; new_vias=[]; new_holes=[]
if os.path.exists(added_file):
    aj=json.load(open(added_file))
    for s in aj['segs']: new_tracks.append((s[0],int(s[1]),float(s[2]),float(s[3]),float(s[4]),float(s[5]),6.0))
    for v in aj['vias']: new_vias.append((v[0],float(v[1]),float(v[2]),15.75)); new_holes.append((v[0],float(v[1]),float(v[2]),11.811))
    print('入模新铜 segs=%d vias=%d'%(len(new_tracks),len(new_vias)),flush=True)
d=dict(base); d['tracks']=base['tracks']+new_tracks; d['vias']=base['vias']+new_vias; d['holes']=base['holes']+new_holes
net=sys.argv[1]; label=sys.argv[2]
sx,sy,slay=float(sys.argv[3]),float(sys.argv[4]),int(sys.argv[5])
box=tuple(float(v) for v in sys.argv[6].split(','))
X0,X1,Y0,Y1=[int(v) for v in box]; S=10
cnt=Counter()
for c in model['components']:
    for p in c.get('pads') or []:
        if (p.get('net') or '')!=net: continue
        x,y=float(p['x']),float(p['y'])
        for lay in (1,2,15,16,17,18):
            for i in ent(net,lay,x,y): cnt[i]+=1
bylay={}
for i,c in cnt.items():
    lay=fills[i][1]
    if lay not in bylay or c>bylay[lay][1]: bylay[lay]=(i,c)
# 终点认该网全部条目中焊盘数>=2 者（多条目岛），不再只认每层最大值
big_entries=[i for i,c in cnt.items() if c>=2]
for i in big_entries:
    lay=fills[i][1]
    if lay not in bylay: bylay[lay]=(i,cnt[i])
goals={lay:set() for lay in (1,2,15,16,17,18)}
for mi in big_entries:
    lay=fills[mi][1]
    for yy in range(Y0,Y1,S):
        for xx in range(X0,X1,S):
            if mi in ent(net,lay,xx,yy): goals[lay].add((xx,yy))
for c in model['components']:
    for p in c.get('pads') or []:
        if (p.get('net') or '')!=net: continue
        x,y=float(p['x']),float(p['y'])
        lays=(1,2,15,16,17,18) if int(p.get('layer') or 0)==12 else (int(p['layer']),)
        hit=any(bylay.get(lay,(None,))[0] in ent(net,lay,x,y) for lay in lays)
        if not hit: continue
        gx,gy=int(round(x/10)*10),int(round(y/10)*10)
        if X0<=gx<X1 and Y0<=gy<Y1:
            for lay in (1,2,15,16,17,18): goals[lay].add((gx,gy))
print('bylay:',bylay,'goals:',{k:len(v) for k,v in goals.items()},flush=True)
tracks_by_layer={}
for (n,lay,ax,ay,bx,by,w) in d['tracks']: tracks_by_layer.setdefault(lay,[]).append((n,ax,ay,bx,by,w))
pads_all=d['pads']; vias_all=d['vias']; holes_all=d['holes']; ob=d.get('box') or (0,-3228,3937,0)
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
sx10,sy10=int(round(sx/10)*10),int(round(sy/10)*10)
dist={}; prev={}; pq=[]
for lay in ([int(v) for v in os.environ['SLAYONLY'].split(',')] if os.environ.get('SLAYONLY') else LAYERS):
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
out='.work_route_20261205/bridge/B01_SUPERVISOR_45_%s.json'%label
json.dump({'net':net,'start':[sx,sy],'slay':slay,'runs':[(r[0],r[1],r[2],r[3],r[4]) for r in runs],'vias':vias_out,'bad':bad},open(out,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('saved',out,'runs',len(runs),'vias',len(vias_out),'bad',len(bad))
for r in runs: print('  L%d (%s,%s)->(%s,%s)'%(r[0],r[1],r[2],r[3],r[4]))
if not bad:
    aj=json.load(open(added_file)) if os.path.exists(added_file) else {'segs':[],'vias':[]}
    ek={(s[0],s[1],min(s[2],s[4]),min(s[3],s[5]),max(s[2],s[4]),max(s[3],s[5])) for s in aj['segs']}
    for r in runs:
        k=(net,r[0],min(r[1],r[3]),min(r[2],r[4]),max(r[1],r[3]),max(r[2],r[4]))
        if k not in ek: aj['segs'].append([net,r[0],r[1],r[2],r[3],r[4]])
    vk={(v[0],v[1],v[2]) for v in aj['vias']}
    for (vx,vy) in vias_out:
        if (net,vx,vy) not in vk: aj['vias'].append([net,vx,vy])
    json.dump(aj,open(added_file,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('入模累计 segs=%d vias=%d'%(len(aj['segs']),len(aj['vias'])))
