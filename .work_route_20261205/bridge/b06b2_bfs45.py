#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b2 45 度重规划（离线）：8 向 grid BFS（H/V/45°），逐簇串行入模。
模型 = snap_now（删半成品后的干净盘面：4891 段 + 874 孔）+ 已规划簇段/孔逐步加入。
终点 = 同网主填充条目格点（按焊盘计数最大的条目，任一功能层）或已连通焊盘环点吸附。
用法: python b06b2_bfs45.py   # 顺序跑六簇，逐簇落盘并打印化简前后段数
簇定义（起点均为既有链自由端/孔心，层已核）：
 Efree   GND  (320,1820) L17   -> 主222/127
 Bfree   +5V  (330,2000) L17   -> 主176/66 或 U8066:20 环
 Afree   +5V  (300,1997.2) L17 -> 同上（注水经(270,1980)孔汇入 B 尾）
 hole894 GND  (253,1341.2) L18 -> 主222/127（终点 (920,2330) 附近，沿 L1/L15）
 Ffree   GND  (890,1410) L2    -> 主127
 ccd8ch  GND  (280,2260) L2    -> 主127（终点 (510,2360)）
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

snap=json.load(open('.work_route_20261205/bridge/B06A_CONV2_b2_snap_now.json')); fix(snap)
fills=FIL.load('.work_route_20261205/dumps_now/B06A_CONV2_b2.json')
def ent(net,lay,x,y): return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
from collections import Counter
base=X.build(snap)
# 已规划新铜容器（串行入模）
new_tracks=[]  # (net,lay,x1,y1,x2,y2,w)
new_vias=[]    # (net,x,y,dia)
new_holes=[]   # (net,x,y,hd)
def model_d():
    d=dict(base)
    d['tracks']=base['tracks']+new_tracks
    d['vias']=base['vias']+new_vias
    d['holes']=base['holes']+new_holes
    return d
def mains(net):
    cnt=Counter()
    for c in snap['components']:
        for p in c.get('pads') or []:
            if (p.get('net') or '')!=net: continue
            x,y=float(p['x']),float(p['y'])
            for lay in (1,2,15,16,17,18):
                for i in ent(net,lay,x,y): cnt[i]+=1
    out={}
    for i,c in cnt.items():
        lay=fills[i][1]
        if lay not in out or c>out[lay][1]: out[lay]=(i,c)
    return out
LAYERS=[1,2,15,16,17,18]; S=10
def goals_for(net,box):
    X0,X1,Y0,Y1=[int(v) for v in box]
    mm=mains(net); goals={lay:set() for lay in LAYERS}
    for lay,(mi,c) in mm.items():
        for yy in range(Y0,Y1,S):
            for xx in range(X0,X1,S):
                if mi in ent(net,lay,xx,yy): goals[lay].add((xx,yy))
    # 已连通电源焊盘环点（中心在该网主填充条目内）
    for c in snap['components']:
        for p in c.get('pads') or []:
            if (p.get('net') or '')!=net: continue
            x,y=float(p['x']),float(p['y'])
            lays=(1,2,15,16,17,18) if int(p.get('layer') or 0)==12 else (int(p['layer']),)
            hit=any(mm.get(lay,(None,))[0] in ent(net,lay,x,y) for lay in lays)
            if not hit: continue
            gx,gy=int(round(x/10)*10),int(round(y/10)*10)
            if X0<=gx<X1 and Y0<=gy<Y1:
                for lay in LAYERS: goals[lay].add((gx,gy))
    return goals
def bfs45(net,start,slay,box,model):
    X0,X1,Y0,Y1=[int(v) for v in box]
    goals=goals_for(net,box)
    tracks_by_layer={}
    for (n,lay,ax,ay,bx,by,w) in model['tracks']: tracks_by_layer.setdefault(lay,[]).append((n,ax,ay,bx,by,w))
    pads_all=model['pads']; vias_all=model['vias']; holes_all=model['holes']
    ob=model.get('box') or (0,0,3937,3228)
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
        for (n,lay,tx1,ty1,tx2,ty2,w) in model['tracks']:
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
    sx,sy=start; sx10,sy10=int(round(sx/10)*10),int(round(sy/10)*10)
    dist={}; prev={}; pq=[]
    dist[(slay,sx10,sy10)]=0; heapq.heappush(pq,(0,(slay,sx10,sy10)))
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
                wgt=du+1
                if dist.get(v,1e9)>wgt: dist[v]=wgt; prev[v]=u; heapq.heappush(pq,(wgt,v))
        for dx,dy in DIRS:
            nx,ny=x+dx,y+dy
            if not (X0<=nx<X1 and Y0<=ny<Y1): continue
            cost=1.0 if (dx==0 or dy==0) else 1.414
            if not segok(lay,x,y,nx,ny): continue
            v=(lay,nx,ny)
            if dist.get(v,1e9)>du+cost: dist[v]=du+cost; prev[v]=u; heapq.heappush(pq,(du+cost,v))
    print('  found',found,'t=%.1fs'%(time.time()-t0),flush=True)
    if not found: return None
    path=[]; u=found
    while u is not None: path.append(u); u=prev.get(u)
    path.reverse()
    runs=[]; vias_out=[]
    for k in range(1,len(path)):
        l1,x1,y1=path[k-1]; l2,x2,y2=path[k]
        if l1!=l2: vias_out.append((x1,y1)); continue
        dxn, dyn = (x2-x1)//10, (y2-y1)//10
        dn=(dxn,dyn)
        if runs and runs[-1][0]==l1 and runs[-1][3]==x1 and runs[-1][4]==y1 and runs[-1][5]==dn:
            r=runs[-1]; runs[-1]=(r[0],r[1],r[2],x2,y2,dn)
        else: runs.append((l1,x1,y1,x2,y2,dn))
    # 化简：相邻同层两段若合成一段仍合法（seg_bad 对干净模型空），合并
    model_dd=model_d()
    def seg_ok_exact(net_,lay,ax,ay,bx,by):
        return not X.seg_bad(model_dd,net_,lay,ax,ay,bx,by,6.0)
    changed=True
    while changed and len(runs)>=2:
        changed=False
        for i in range(len(runs)-1):
            a,b=runs[i],runs[i+1]
            if a[0]!=b[0]: continue
            if not (a[3]==b[1] and a[4]==b[2]): continue
            if seg_ok_exact(net,a[0],a[1],a[2],b[3],b[4]):
                runs=runs[:i]+[(a[0],a[1],a[2],b[3],b[4],(0,0))]+runs[i+2:]; changed=True; break
    bad=[]
    for r in runs:
        bb=X.seg_bad(model_dd,net,r[0],r[1],r[2],r[3],r[4],6.0)
        if bb: bad.append((r,bb[:2]))
    for (vx,vy) in vias_out:
        bb=[t for t in X.via_bad(model_dd,net,vx,vy) if not (t[0]=='hole' and abs(t[2]+11.811)<0.1)]
        if bb: bad.append((('via',vx,vy),bb[:2]))
    return {'runs':[(r[0],r[1],r[2],r[3],r[4]) for r in runs],'vias':vias_out,'bad':bad}
CLUSTERS=[
 ('Efree','GND',(320,1820),17,(100,1200,1500,2700)),
 ('Bfree','+5V',(330,2000),17,(100,1200,1500,2700)),
 ('Afree','+5V',(300,1997.2),17,(100,1200,1500,2700)),
 ('hole894','GND',(253,1341.2),18,(0,1600,1000,2800)),
 ('Ffree','GND',(890,1410),2,(200,2000,800,2500)),
 ('ccd8ch','GND',(280,2260),2,(0,1200,1800,2800)),
]
allplan={'segs':[],'vias':[]}
for (lab,net,start,slay,box) in CLUSTERS:
    print('=== %s %s start=%s L%d box=%s'%(lab,net,start,slay,box),flush=True)
    model=model_d()
    r=bfs45(net,start,slay,box,model)
    if r is None:
        print('  NO PATH'); continue
    print('  runs=%d vias=%d bad=%d'%(len(r['runs']),len(r['vias']),len(r['bad'])),flush=True)
    for rr in r['runs'][:8]: print('   L%d (%s,%s)->(%s,%s)'%rr)
    if r['bad']: print('  BAD:',r['bad'][:3])
    json.dump({'net':net,'start':list(start),'slay':slay,'runs':r['runs'],'vias':r['vias'],'bad':r['bad']},open('.work_route_20261205/bridge/B06A_CONV2_b2_45_%s.json'%lab,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
    for (lay,x1,y1,x2,y2) in r['runs']:
        t=(net,lay,float(x1),float(y1),float(x2),float(y2),6.0)
        if t not in new_tracks: new_tracks.append(t)
        allplan['segs'].append([net,lay,x1,y1,x2,y2])
    for (vx,vy) in r['vias']:
        if (net,float(vx),float(vy),15.75) not in new_vias:
            new_vias.append((net,float(vx),float(vy),15.75)); new_holes.append((net,float(vx),float(vy),11.811))
        allplan['vias'].append([net,vx,vy])
json.dump(allplan,open('.work_route_20261205/bridge/B06A_CONV2_b2_45_raw.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('TOTAL segs',len(allplan['segs']),'vias',len(allplan['vias']))
