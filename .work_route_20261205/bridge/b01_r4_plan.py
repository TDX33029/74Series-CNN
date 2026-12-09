#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 r4 规划（模板法）：终点=既有已连通线段【端点】或已连通焊盘【中心】（精确坐标吸附）。
BFS 网格只作找路，终点坐标必须替换为精确端点/中心，首段自焊盘中心/未连线端点出发。
逐簇串行入模。用法: python b01_r4_plan.py <net> <label> <sx> <sy> <box>
坐标吸附容差来自既有端点列表（精确值），不做 10mil 取整吸附到目标点。
"""
import json, os, sys, math, heapq, time
from collections import defaultdict
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT); sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X, fills as FIL

EXTRA=1.0; WNEW=6.0; LAYERS=[1,2,15,16,17,18]
def fix(snap):
    for c in snap['components']:
        for p in c.get('pads') or []:
            sh=p.get('shape') or []
            if len(sh)>=3 and isinstance(sh[1],(int,float)) and isinstance(sh[2],(int,float)) and min(sh[1],sh[2])<5 and max(sh[1],sh[2])>=20:
                if str(sh[0]).upper().startswith('OVAL'): p['width']=float(sh[2]); p['height']=float(sh[1])*39.3701
                else: p['width']=float(sh[1])*39.3701; p['height']=float(sh[2])

model=json.load(open('.work_route_20261205/bridge/B01_SUPERVISOR_snap_now.json')); fix(model)
base=X.build(model)
d={'tracks':[],'pads':base['pads'],'vias':list(base['vias']),'holes':list(base['holes']),'box':base['box']}
for ln,(n,lay,x1,y1,x2,y2,w) in zip(model['copper']['lines'], base['tracks']):
    d['tracks'].append((n,lay,x1,y1,x2,y2,float(ln.get('lineWidth') or ln.get('width') or 6)))
ob=d['box'] or (0,-3228.3465,3937.008,0)
net=sys.argv[1]; label=sys.argv[2]
sx,sy=float(sys.argv[3]),float(sys.argv[4])
box=tuple(float(v) for v in sys.argv[6].split(',')) if len(sys.argv)>6 else (ob[0]+20,ob[2]-20,ob[1]+20,ob[3]-20)
X0,X1,Y0,Y1=[int(v) for v in box]; S=10
slaymode=sys.argv[5] if len(sys.argv)>5 else 'all'
start_lays=LAYERS if slaymode=='all' else [int(v) for v in slaymode.split(',') if v]

# 原生未连集（r2 写后，43 条）— 按全称 id
rec=json.load(open('.work_route_20261205/bridge/B01_SUPERVISOR_r2_apply.json'))
reported=set()
for v in rec.get('violations') or []:
    if v.get('rule')=='Connection Error':
        for o in (v.get('objs') or []): reported.add(str(o))
print('reported(objs r2):',len(reported),flush=True)

# 已连通候选端点：既有同网线段端点（线 id 不在 reported）+ 已连通焊盘中心（pid 不在 reported）
endpoints=[]  # (lay,x,y,kind,label)
for ln in model['copper']['lines']:
    if (ln.get('net') or '')!=net: continue
    if str(ln.get('primitiveId') or '') in reported: continue
    lay=int(ln.get('layer') or 1)
    endpoints.append((lay,float(ln['startX']),float(ln['startY']),'TE',str(ln.get('primitiveId') or '')[:8]))
    endpoints.append((lay,float(ln['endX']),float(ln['endY']),'TE',str(ln.get('primitiveId') or '')[:8]))
for c in model['components']:
    for p in c.get('pads') or []:
        if (p.get('net') or '')!=net: continue
        if str(p.get('primitiveId') or '') in reported: continue
        lay=int(p.get('layer') or 0); lays=LAYERS if lay==12 else [lay]
        for l in lays: endpoints.append((l,float(p['x']),float(p['y']),'PC',c.get('designator')+'.'+str(p.get('number') or p.get('padNumber') or '')))
# 已有入模新铜的端点
added_file='.work_route_20261205/bridge/B01_SUPERVISOR_r4added.json'
if os.path.exists(added_file):
    aj=json.load(open(added_file))
    for s in aj['segs']:
        d['tracks'].append((s[0],int(s[1]),float(s[2]),float(s[3]),float(s[4]),float(s[5]),WNEW))
        if s[0]==net:
            endpoints.append((int(s[1]),float(s[2]),float(s[3]),'NEW',str(s[1])))
            endpoints.append((int(s[1]),float(s[4]),float(s[5]),'NEW',str(s[1])))
    for v in aj['vias']:
        d['vias'].append((v[0],float(v[1]),float(v[2]),15.75)); d['holes'].append((v[0],float(v[1]),float(v[2]),11.81))
    print('入模新铜 segs=%d vias=%d'%(len(aj['segs']),len(aj['vias'])),flush=True)
print(' endpoints(net=%s): %d'%(net,len(endpoints)),flush=True)
# 终点格点映射：网格点 -> 精确端点列表（吸附容差 30mil；但落点用精确坐标）
goal_map=defaultdict(list)  # (lay,gx,gy) -> [(ex,ey,kind,label)]
for (lay,ex,ey,kind,lab) in endpoints:
    gx,gy=int(round(ex/10)*10),int(round(ey/10)*10)
    if X0<=gx<X1 and Y0<=gy<Y1: goal_map[(lay,gx,gy)].append((ex,ey,kind,lab))

tracks_by_layer=defaultdict(list)
for t in d['tracks']: tracks_by_layer[t[1]].append(t)
def seg_ok_fast(lay,ax,ay,bx,by):
    for (n,l2,tx1,ty1,tx2,ty2,w) in tracks_by_layer.get(lay,()):
        if n==net: continue
        if max(ax,bx)<min(tx1,tx2)-25 or min(ax,bx)>max(tx1,tx2)+25: continue
        if max(ay,by)<min(ty1,ty2)-25 or min(ay,by)>max(ty1,ty2)+25: continue
        if X.seg_seg((ax,ay,bx,by),(tx1,ty1,tx2,ty2))-(WNEW+w)/2.0 < X.CLR_TRK+EXTRA: return False
    for p in d['pads']:
        if p[0]==net or p[1] not in (0,lay): continue
        if max(ax,bx)<p[2]-p[4]/2-25 or min(ax,bx)>p[2]+p[4]/2+25: continue
        if max(ay,by)<p[3]-p[5]/2-25 or min(ay,by)>p[3]+p[5]/2+25: continue
        if X.seg_pad_dist(p,ax,ay,bx,by,WNEW) < X.CLR_PAD+EXTRA: return False
    for (n,vx,vy,vd) in d['vias']:
        if n==net: continue
        if abs(vx-(ax+bx)/2)>130 or abs(vy-(ay+by)/2)>130: continue
        if X.seg_pt(ax,ay,bx,by,vx,vy)-vd/2.0-WNEW/2.0 < X.CLR_VIA+EXTRA: return False
    return min(ax,bx)>=ob[0]+14.8 and max(ax,bx)<=ob[2]-14.8 and min(ay,by)>=ob[1]+14.8 and max(ay,by)<=ob[3]-14.8
def via_ok_fast(x,y):
    r=7.875
    for (n,lay,tx1,ty1,tx2,ty2,w) in d['tracks']:
        if n==net: continue
        if abs(x-(tx1+tx2)/2)>abs(tx2-tx1)/2+45 or abs(y-(ty1+ty2)/2)>abs(ty2-ty1)/2+45: continue
        if X.seg_pt(tx1,ty1,tx2,ty2,x,y)-w/2.0 < r+X.CLR_VIA+EXTRA: return False
    for p in d['pads']:
        if p[0]==net: continue
        if abs(p[2]-x)>p[4]/2+45 or abs(p[3]-y)>p[5]/2+45: continue
        if X.pad_dist(p,x,y) < r+X.CLR_PAD+EXTRA: return False
    for (n,vx,vy,vd) in d['vias']:
        if n==net: continue
        if abs(vx-x)>65 or abs(vy-y)>65: continue
        if math.hypot(vx-x,vy-y)-vd/2.0 < r+X.CLR_VIA+EXTRA: return False
    for (n,hx,hy,hd) in d['holes']:
        if math.hypot(hx-x,hy-y)-(hd+11.811)/2.0 < X.CLR_HOLE+EXTRA: return False
    return x>=ob[0]+20 and y>=ob[1]+20 and x<=ob[2]-20 and y<=ob[3]-20

sx10,sy10=int(round(sx/10)*10),int(round(sy/10)*10)
dist={}; prev={}; pq=[]
for lay in start_lays:
    dist[(lay,sx10,sy10)]=0.0; heapq.heappush(pq,(0.0,(lay,sx10,sy10)))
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
    if (lay,x,y) in goal_map and math.hypot(x-sx10,y-sy10)>20:
        found=u; break
    if viaok(x,y):
        for l2 in LAYERS:
            if l2==lay: continue
            v=(l2,x,y)
            if dist.get(v,1e18)>du+1: dist[v]=du+1; prev[v]=u; heapq.heappush(pq,(du+1,v))
    for dx,dy in DIRS:
        nx,ny=x+dx,y+dy
        if not (X0<=nx<X1 and Y0<=ny<Y1): continue
        cost=1.0 if (dx==0 or dy==0) else 1.414
        if not segok(lay,x,y,nx,ny): continue
        v=(lay,nx,ny)
        if dist.get(v,1e18)>du+cost: dist[v]=du+cost; prev[v]=u; heapq.heappush(pq,(du+cost,v))
print('found(grid)',found,'t=%.1fs'%(time.time()-t0),flush=True)
if not found: sys.exit(2)
path=[]; u=found
while u is not None: path.append(u); u=prev.get(u)
path.reverse()
# 把首尾格点替换为精确坐标：起点 (sx,sy) 精确；终点取 goal_map 中距格点最近的精确端点
glay,gx,gy=found
cands=goal_map[(glay,gx,gy)]
ex,ey,kind,lab=min(cands,key=lambda c: math.hypot(c[0]-gx,c[1]-gy))
print('exact goal:',(glay,ex,ey,kind,lab),flush=True)
# 重建 runs（格点路径 -> 精确首尾）
pts=[]
for (lay,x,y) in path: pts.append((lay,float(x),float(y)))
pts[0]=(pts[0][0],sx,sy)
pts[-1]=(glay,float(ex),float(ey))
runs=[]; vias_out=[]
for k in range(1,len(pts)):
    l1,x1,y1=pts[k-1]; l2,x2,y2=pts[k]
    if l1!=l2: vias_out.append((x1,y1)); continue
    dx,dy=int(round((x2-x1)/10)),int(round((y2-y1)/10))
    dn=(dx,dy)
    if runs and runs[-1][0]==l1 and runs[-1][3]==x1 and runs[-1][4]==y1 and runs[-1][5]==dn:
        r=runs[-1]; runs[-1]=(r[0],r[1],r[2],x2,y2,dn)
    else: runs.append((l1,x1,y1,x2,y2,dn))
def seg_ok_exact(lay,ax,ay,bx,by):
    return not X.seg_bad(d,net,lay,ax,ay,bx,by,WNEW,extra=EXTRA)
changed=True
while changed and len(runs)>=2:
    changed=False
    for i in range(len(runs)-1):
        a,b=runs[i],runs[i+1]
        if a[0]!=b[0]: continue
        if not (a[3]==b[1] and a[4]==b[2]): continue
        if seg_ok_exact(a[0],a[1],a[2],b[3],b[4]):
            runs=runs[:i]+[(a[0],a[1],a[2],b[3],b[4],(0,0))]+runs[i+2:]; changed=True; break
# TODO(TEMPLATE): 起点引出段须包含焊盘中心精确坐标；中间拐点用整数坐标（BFS 格点已整数）
bad=[]
for r in runs:
    bb=X.seg_bad(d,net,r[0],r[1],r[2],r[3],r[4],WNEW,extra=EXTRA)
    if bb: bad.append((r,bb[:2]))
for (vx,vy) in vias_out:
    bb=[t for t in X.via_bad(d,net,vx,vy,extra=EXTRA) if not (t[0]=='hole' and t[2]<0)]
    if bb: bad.append((('via',vx,vy),bb[:2]))
out='.work_route_20261205/bridge/B01_SUPERVISOR_r4_%s.json'%label
json.dump({'net':net,'label':label,'start':[sx,sy],'slaymode':slaymode,'box':list(box),'found':found,'goal_exact':[glay,ex,ey,kind,lab],
           'runs':[(r[0],r[1],r[2],r[3],r[4]) for r in runs],'vias':vias_out,'bad':bad},open(out,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('saved',out,'runs',len(runs),'vias',len(vias_out),'bad',len(bad),'goal',kind,lab)
for r in runs: print('  L%d (%s,%s)->(%s,%s)'%(r[0],r[1],r[2],r[3],r[4]))
print(' vias:',vias_out)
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
else:
    print('BAD 未入模')
