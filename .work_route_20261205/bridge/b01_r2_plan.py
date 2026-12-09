#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 第二轮规划（离线，45 度逐簇串行入模，修正线宽口径 + 已连通铜面终点）。
模型 = 当前盘面 snap_now（18 电源对象已删、fix1 新铜已清，Connection 49）。
终点三类（须落在原生已连通对象铜面）：
  A) 已连通焊盘环点：同网已连通焊盘（不在未连集）圆周点；
  B) 既有同网线段上点：已连通线段（含紧邻网格点吸附）；
  C) 既有同网孔环点：已连通孔环（孔中心距 <= 30）邻域。
主条目内距起点 >60mil 的格点只作兜底（兜底桥须在报告标注，优先 A/B/C）。
修正口径：tracks 用 lineWidth（10/20/9.8425），seg/via 判定加 EXTRA=1.0 余量；
新铜宽度 6.0。规划完即入模（新增段/孔进 d 字典），逐簇 exact 复验。
用法: python b01_r2_plan.py <net> <label> <sx> <sy> <slaymode> <box> [seed]
  slaymode: 'all' 或 '1,2,...' 只在这些层起步；box=x0,x1,y0,y1（负Y原样）。
seed: 终点吸附容差（mil，默认 30）。
"""
import json, os, sys, math, heapq, time
from collections import defaultdict
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT); sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X, fills as FIL

EXTRA=1.0
WNEW=6.0
LAYERS=[1,2,15,16,17,18]

def fix(snap):
    for c in snap['components']:
        for p in c.get('pads') or []:
            sh=p.get('shape') or []
            if len(sh)>=3 and isinstance(sh[1],(int,float)) and isinstance(sh[2],(int,float)) and min(sh[1],sh[2])<5 and max(sh[1],sh[2])>=20:
                if str(sh[0]).upper().startswith('OVAL'): p['width']=float(sh[2]); p['height']=float(sh[1])*39.3701
                else: p['width']=float(sh[1])*39.3701; p['height']=float(sh[2])

model=json.load(open(os.environ.get('B01MODEL','.work_route_20261205/bridge/B01_SUPERVISOR_snap_now.json'))); fix(model)
fills=FIL.load('.work_route_20261205/dumps_now/B01_SUPERVISOR.json')
_u=json.load(open('.work_route_20261205/bridge/B01_SUPERVISOR_unc_full.json'))
unc=set(_u['unc_full'])  # 全称 id（前 8 位对同组件多焊盘会碰撞，禁用）
# build + 线宽修正
d0=X.build(model)
d={'tracks':[], 'pads':d0['pads'], 'vias':list(d0['vias']), 'holes':list(d0['holes']), 'box':d0['box']}
lineid={}
for ln,(n,lay,x1,y1,x2,y2,w) in zip(model['copper']['lines'], d0['tracks']):
    w2=float(ln.get('lineWidth') or ln.get('width') or 6)
    d['tracks'].append((n,lay,x1,y1,x2,y2,w2))
    lineid[str(ln.get('primitiveId') or '')[:8]]=(n,lay,x1,y1,x2,y2,w2)
viaid={}
for v in model['copper']['vias']:
    viaid[str(v.get('primitiveId') or '')[:8]]=(v.get('net') or '', float(v['x']), float(v['y']))
# 入模新铜
added_file='.work_route_20261205/bridge/B01_SUPERVISOR_r2added.json'
if os.path.exists(added_file):
    aj=json.load(open(added_file))
    for s in aj['segs']:
        d['tracks'].append((s[0],int(s[1]),float(s[2]),float(s[3]),float(s[4]),float(s[5]),WNEW))
    for v in aj['vias']:
        d['vias'].append((v[0],float(v[1]),float(v[2]),15.75))
        d['holes'].append((v[0],float(v[1]),float(v[2]),11.81))
    print('入模新铜 segs=%d vias=%d'%(len(aj['segs']),len(aj['vias'])),flush=True)
ob=d['box'] or (0,-3228.3465,3937.008,0)

def ent(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]

net=sys.argv[1]; label=sys.argv[2]
sx,sy=float(sys.argv[3]),float(sys.argv[4])
slaymode=sys.argv[5] if len(sys.argv)>5 else 'all'
box=tuple(float(v) for v in sys.argv[6].split(',')) if len(sys.argv)>6 else (ob[0]+20,ob[2]-20,ob[1]+20,ob[3]-20)
SEED=float(sys.argv[7]) if len(sys.argv)>7 else 30.0
X0,X1,Y0,Y1=[int(v) for v in box]; S=10

# 已连通焊盘（同网、primitiveId 全称不在未连集；短 id 对多焊盘组件会碰撞，禁止用短 id）
unc_pads=set()  # (des,num)
for c in model['components']:
    for p in c.get('pads') or []:
        pid=str(p.get('primitiveId') or '')
        if pid and pid in unc: unc_pads.add((c.get('designator'),str(p.get('number') or p.get('padNumber') or '')))
conn_pads=[]
for c in model['components']:
    for p in c.get('pads') or []:
        if (p.get('net') or '')!=net: continue
        des=c.get('designator'); num=str(p.get('number') or p.get('padNumber') or '')
        if (des,num) in unc_pads: continue
        x,y=float(p['x']),float(p['y'])
        lay=int(p.get('layer') or 0)
        lays=LAYERS if lay==12 else [lay]
        conn_pads.append((des,num,x,y,lays))
print('connected pads(net=%s): %d'%(net,len(conn_pads)),flush=True)

# 主条目（焊盘计数最大者，逐层）作兜底终点 + 终点三类集合
cnt=defaultdict(int)
padxy=[(des,num,x,y) for (des,num,x,y,lays) in conn_pads]
for (des,num,x,y) in padxy:
    for lay in LAYERS:
        for i in ent(net,lay,x,y): cnt[i]+=1
bylay={}
for i,c in cnt.items():
    lay=fills[i][1]
    if lay not in bylay or c>bylay[lay][1]: bylay[lay]=(i,c)
print('main entries bylay:',bylay,flush=True)

goals={lay:set() for lay in LAYERS}   # A/B/C 类落点（网格点）
goal_kind={}
def add_goal(lay,x,y,kind):
    goals[lay].add((x,y)); goal_kind[(lay,x,y)]=kind
# A) 已连通焊盘圆周点
for (des,num,x,y,lays) in conn_pads:
    for lay in lays:
        for r in (18.0,):
            for k in range(12):
                a=2*math.pi*k/12.0
                gx,gy=int(round((x+r*math.cos(a))/10)*10),int(round((y+r*math.sin(a))/10)*10)
                if X0<=gx<X1 and Y0<=gy<Y1: add_goal(lay,gx,gy,'A')
        gx,gy=int(round(x/10)*10),int(round(y/10)*10)
        if X0<=gx<X1 and Y0<=gy<Y1: add_goal(lay,gx,gy,'A')
# B) 既有同网已连通线段点：终点吸附到线段最近点（逐格判定：格点距同网已连通线段 <=30）
conn_lines=[t for t in d['tracks'] if t[0]==net and str(t)==t]  # 全部同网线；未连线单独排除在下方
# 未连线 id 集（定位）：unc 里的线 id 不算已连通（全称匹配）
unc_lines={str(ln.get('primitiveId') or ''):True for ln in model['copper']['lines'] if str(ln.get('primitiveId') or '') in unc}
conn_tracks=[]
for ln,(n,lay,x1,y1,x2,y2,w) in zip(model['copper']['lines'], d0['tracks']):
    k=str(ln.get('primitiveId') or '')
    if n!=net or k in unc: continue
    conn_tracks.append((lay,x1,y1,x2,y2))
print('connected tracks(net=%s): %d  unconnected tracks: %d'%(net,len(conn_tracks),len(unc_lines)),flush=True)
for yy in range(Y0,Y1,S):
    for xx in range(X0,X1,S):
        for (lay,x1,y1,x2,y2) in conn_tracks:
            if X.seg_pt(x1,y1,x2,y2,xx,yy)<=SEED:
                add_goal(lay,xx,yy,'B'); break
# C) 既有同网已连通孔环点
conn_vias=[]
for v in model['copper']['vias']:
    k=str(v.get('primitiveId') or '')
    if (v.get('net') or '')!=net or k in unc: continue
    conn_vias.append((float(v['x']),float(v['y'])))
print('connected vias(net=%s): %d'%(net,len(conn_vias)),flush=True)
for yy in range(Y0,Y1,S):
    for xx in range(X0,X1,S):
        for (vx,vy) in conn_vias:
            if math.hypot(xx-vx,yy-vy)<=SEED:
                for lay in LAYERS: add_goal(lay,xx,yy,'C')
                break
# D) 兜底：主条目格点（须距起点 >60）
main_goals={lay:set() for lay in LAYERS}
for lay,(mi,c) in bylay.items():
    for yy in range(Y0,Y1,S):
        for xx in range(X0,X1,S):
            if mi in ent(net,lay,xx,yy): main_goals[lay].add((xx,yy))
print('goals A/B/C:',{k:len(v) for k,v in goals.items()},' mainD:',{k:len(v) for k,v in main_goals.items()},flush=True)
from collections import Counter as _C
print(' goal kinds:',_C(goal_kind.values()),flush=True)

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
start_lays=LAYERS if slaymode=='all' else [int(v) for v in slaymode.split(',') if v]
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
found=None; found_kind=None; t0=time.time()
while pq:
    du,u=heapq.heappop(pq)
    if du!=dist[u]: continue
    lay,x,y=u
    if (x,y) in goals.get(lay,()) and math.hypot(x-sx10,y-sy10)>30:
        found=u; found_kind=goal_kind.get((lay,x,y),'A/B/C'); break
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
if not found:
    print('A/B/C 无路，试兜底D（主条目）...',flush=True)
    # 兜底：清空重跑至 D
    dist={}; prev={}; pq=[]
    for lay in start_lays:
        dist[(lay,sx10,sy10)]=0.0; heapq.heappush(pq,(0.0,(lay,sx10,sy10)))
    while pq:
        du,u=heapq.heappop(pq)
        if du!=dist[u]: continue
        lay,x,y=u
        if (x,y) in main_goals.get(lay,()) and math.hypot(x-sx10,y-sy10)>60:
            found=u; found_kind='D-兜底主条目'; break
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
print('found',found,'kind',found_kind,'t=%.1fs'%(time.time()-t0),flush=True)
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
bad=[]
for r in runs:
    bb=X.seg_bad(d,net,r[0],r[1],r[2],r[3],r[4],WNEW,extra=EXTRA)
    if bb: bad.append((r,bb[:2]))
for (vx,vy) in vias_out:
    bb=[t for t in X.via_bad(d,net,vx,vy,extra=EXTRA) if not (t[0]=='hole' and abs(t[2]+11.811-2*0)<0.1 and math.hypot(vx - vx, vy - vy)<0.01)]
    # 自身孔伪报：hole 项中与自身同坐标的 -11.81 项剔除（新孔坐标即自身）
    bb=[t for t in bb if not (t[0]=='hole' and t[2]<0)]
    if bb: bad.append((('via',vx,vy),bb[:2]))
out='.work_route_20261205/bridge/B01_SUPERVISOR_r2_%s.json'%label
json.dump({'net':net,'label':label,'start':[sx,sy],'slaymode':slaymode,'box':list(box),'found':found,'found_kind':found_kind,
           'runs':[(r[0],r[1],r[2],r[3],r[4]) for r in runs],'vias':vias_out,'bad':bad},open(out,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('saved',out,'runs',len(runs),'vias',len(vias_out),'bad',len(bad),'kind',found_kind)
for r in runs: print('  L%d (%s,%s)->(%s,%s)'%(r[0],r[1],r[2],r[3],r[4]))
print(' vias:',vias_out)
if not bad and found_kind!='D-兜底主条目':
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
elif bad:
    print('BAD 未入模，需处理')
else:
    print('D兜底未入模（待定性）')
