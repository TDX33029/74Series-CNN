#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B06b2 删后模型替代桥规划（离线，快速预筛 + exact 复验）。
用法: python b06b2_altplan.py <目标短id>   # 逐个目标单独跑，逐个落盘
模型 = snap_now 去掉原生点名(named_ids)对象；终点须在同网主填充且距被删命名段 >30mil。
"""
import json, os, sys, math, heapq, time
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
import exact_clr as X, fills as FIL

def fix(snap):
    for c in snap['components']:
        for p in c.get('pads') or []:
            sh=p.get('shape') or []
            if len(sh)>=3 and isinstance(sh[1],(int,float)) and isinstance(sh[2],(int,float)) and min(sh[1],sh[2])<5 and max(sh[1],sh[2])>=20:
                if str(sh[0]).upper().startswith('OVAL'): p['width']=float(sh[2]); p['height']=float(sh[1])*39.3701
                else: p['width']=float(sh[1])*39.3701; p['height']=float(sh[2])

board='B06A_CONV2_b2'
snap=json.load(open('.work_route_20261205/bridge/%s_snap_now.json'%board))
named=set(json.load(open('.work_route_20261205/bridge/%s_named_ids.json'%board))['named_ids'])
model={'components':snap['components'],'outline':snap.get('outline'),'poured':snap.get('poured'),
       'copper':{'lines':[l for l in snap['copper']['lines'] if l['primitiveId'] not in named],
                 'vias':[v for v in snap['copper']['vias'] if v['primitiveId'] not in named]}}
fix(model); d=X.build(model)
fills=FIL.load('.work_route_20261205/dumps_now/%s.json'%board)
namedsegs=[l for l in snap['copper']['lines'] if l['primitiveId'] in named]
namedbylay={}
for l in namedsegs: namedbylay.setdefault(int(l['layer']),[]).append(l)

def ent(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]

def near_named(lay,x,y,thr=30):
    for l in namedbylay.get(lay,()):
        if X.seg_pt(l['startX'],l['startY'],l['endX'],l['endY'],x,y)<thr: return True
    return False

def mains(net):
    pads=[(float(p['x']),float(p['y'])) for c in snap['components'] for p in (c.get('pads') or []) if p.get('net')==net]
    out={}
    for i,(n,lay,rings,bb) in enumerate(fills):
        if n!=net: continue
        cnt=sum(1 for x,y in pads if FIL.inside([(n,lay,rings,bb)],n,lay,x,y))
        if lay not in out or cnt>out[lay][1]: out[lay]=(i,cnt)
    return out

# 快速预筛索引（按层）
tracks_by_layer={}
for (n,lay,ax,ay,bx,by,w) in d['tracks']: tracks_by_layer.setdefault(lay,[]).append((n,ax,ay,bx,by,w))
pads_all=d['pads']; vias_all=d['vias']

def seg_ok_fast(net,lay,ax,ay,bx,by):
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
    return True

def via_ok_fast(net,x,y):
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
    ob=d.get('box') or (0,0,3937,3228)
    return x>=ob[0]+20 and y>=ob[1]+20 and x<=ob[2]-20 and y<=ob[3]-20

def micro(net,sx,sy,goal_lay,goal_entries,box):
    X0,X1,Y0,Y1=[int(v) for v in box]; S=10
    goals=set()
    for y in range(Y0,Y1,S):
        for x in range(X0,X1,S):
            if any(i in ent(net,goal_lay,x,y) for i in goal_entries) and not near_named(goal_lay,x,y): goals.add((x,y))
    cache={}
    def segok(lay,x1,y1,x2,y2):
        k=(lay,x1,y1,x2,y2)
        if k not in cache: cache[k]=seg_ok_fast(net,lay,x1,y1,x2,y2)
        return cache[k]
    vc={}
    def viaok(x,y):
        if (x,y) not in vc: vc[(x,y)]=via_ok_fast(net,x,y)
        return vc[(x,y)]
    LAYERS=[1,2,15,16,17,18]
    sx10,sy10=int(round(sx/10)*10),int(round(sy/10)*10)
    dist={}; prev={}; pq=[]
    for lay in LAYERS: dist[(lay,sx10,sy10)]=0; heapq.heappush(pq,(0,(lay,sx10,sy10)))
    found=None; t0=time.time()
    while pq:
        du,u=heapq.heappop(pq)
        if du!=dist[u]: continue
        lay,x,y=u
        if lay==goal_lay and (x,y) in goals and math.hypot(x-sx10,y-sy10)>40: found=u; break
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
    print('found',found,'dist',dist.get(found) if found else None,'goals',len(goals),'t=%.1fs'%(time.time()-t0),flush=True)
    if not found: return None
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
    print('vias',vias)
    bad=[]
    for r in runs:
        bb=X.seg_bad(d,net,r[0],r[1],r[2],r[3],r[4],6.0)
        print(' run L%d (%d,%d)->(%d,%d) %s'%(r[0],r[1],r[2],r[3],r[4],bb[:2] if bb else '[]'))
        if bb: bad.append((r,bb[:2]))
    for (vx,vy) in vias:
        bb=[t for t in X.via_bad(d,net,vx,vy) if not (t[0]=='hole' and abs(t[2]+11.81)<0.1)]
        if bb: bad.append((('via',vx,vy),bb[:2]))
    print('exact bad:',len(bad))
    return {'net':net,'start':[sx,sy],'goal_layer':goal_lay,'runs':runs,'vias':vias,'bad':bad}

TGTS={'+5V':{},'+VLED':{}}
disc=json.load(open('.work_route_20261205/bridge/%s_disc_now.json'%board))
for v in disc.get('violations') or []:
    if v.get('rule')=='Connection Error':
        TGTS[v.get('net')][str((v.get('objs') or ['?'])[0])[:8]]=(float(v['x']),float(v['y']))
want=sys.argv[1]
for net,mp in TGTS.items():
    if want in mp:
        tx,ty=mp[want]; mm=mains(net); lay=max(mm,key=lambda k:mm[k][1]); ei=mm[lay][0]
        print('target',net,want,(tx,ty),'goal L%d entry %d'%(lay,ei),flush=True)
        box=(0,3937,0,3228) if os.environ.get('FULLBOX')=='1' else (max(0,tx-800),min(3937,tx+800),max(0,ty-800),min(3228,ty+800))
        r=micro(net,tx,ty,lay,{ei},box)
        out='.work_route_20261205/bridge/%s_alt_%s.json'%(board,want)
        json.dump(r,open(out,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
        print('saved',out)
