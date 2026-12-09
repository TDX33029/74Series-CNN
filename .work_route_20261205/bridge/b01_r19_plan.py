#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 r19（离线）：六链 -> 条目15合法新孔 多层A*。线宽20->10->6, 逐簇入模, 合并终验。
源点为各未连链端点, 终点=同层落入条目15的合法新孔点(孔心)。输出 r19_plan.json。"""
import json, os, sys, math, heapq, time
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT); sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X, fills as FIL
from shapely.geometry import Point
from collections import defaultdict

EXTRA=0.5; LAYERS=[1,2,15,16,17,18]; VIA_R=7.875; VIA_D=15.75; VIA_H=11.811
def fix2(snap):
    for c in snap['components']:
        for p in c.get('pads') or []:
            sh=p.get('shape') or []
            if len(sh)>=3 and isinstance(sh[1],(int,float)) and isinstance(sh[2],(int,float)) and min(sh[1],sh[2])<5 and max(sh[1],sh[2])>=20:
                if str(sh[0]).upper().startswith('OVAL'): p['width']=float(sh[2]); p['height']=float(sh[1])*39.3701
                else: p['width']=float(sh[1])*39.3701; p['height']=float(sh[2])
snap=json.load(open('.work_route_20261205/bridge/B01_SUPERVISOR_snap_now.json',encoding='utf-8')); fix2(snap)
base=X.build(snap)
model={'tracks':[],'pads':base['pads'],'vias':list(base['vias']),'holes':list(base['holes']),'box':base['box']}
for ln,(n,lay,x1,y1,x2,y2,w) in zip(snap['copper']['lines'], base['tracks']):
    model['tracks'].append((n,lay,x1,y1,x2,y2,float(ln.get('lineWidth') or ln.get('width') or 6)))
tb=defaultdict(list)
for t in model['tracks']: tb[int(t[1])].append(t)
BOX=model['box'] or (0,-3228.3465,3937.008,0)
fills=FIL.load('.work_route_20261205/dumps_now/B01_SUPERVISOR.json')
def inF(net,lay,x,y):
    p=Point(x,y)
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def via_bad_new(net,x,y):
    bad=[t for t in X.via_bad(model,net,x,y,r=VIA_R,extra=EXTRA) if not (t[0]=='hole' and t[2]<0)]
    for (n,hx,hy,hd) in model['holes']:
        if math.hypot(hx-x,hy-y)-(hd+VIA_H)/2.0 < X.CLR_HOLE+EXTRA: bad.append(('hole',n,round(math.hypot(hx-x,hy-y)-(hd+VIA_H)/2.0,1),0))
    return bad
def seg_ok_fast(net,lay,ax,ay,bx,by,W):
    for (n2,l2,tx1,ty1,tx2,ty2,w) in tb.get(lay,()):
        if n2==net: continue
        if max(ax,bx)<min(tx1,tx2)-35 or min(ax,bx)>max(tx1,tx2)+35: continue
        if max(ay,by)<min(ty1,ty2)-35 or min(ay,by)>max(ty1,ty2)+35: continue
        if X.seg_seg((ax,ay,bx,by),(tx1,ty1,tx2,ty2))-(W+w)/2.0 < X.CLR_TRK+EXTRA: return False
    for p in model['pads']:
        if p[0]==net or p[1] not in (0,lay): continue
        if max(ax,bx)<p[2]-p[4]/2-35 or min(ax,bx)>p[2]+p[4]/2+35: continue
        if max(ay,by)<p[3]-p[5]/2-35 or min(ay,by)>p[3]+p[5]/2+35: continue
        if X.seg_pad_dist(p,ax,ay,bx,by,W) < X.CLR_PAD+EXTRA: return False
    for (n2,vx,vy,vd) in model['vias']:
        if n2==net: continue
        if abs(vx-(ax+bx)/2)>150 or abs(vy-(ay+by)/2)>150: continue
        if X.seg_pt(ax,ay,bx,by,vx,vy)-vd/2.0-W/2.0 < X.CLR_VIA+EXTRA: return False
    return min(ax,bx)>=BOX[0]+16 and max(ax,bx)<=BOX[2]-16 and min(ay,by)>=BOX[1]+16 and max(ay,by)<=BOX[3]-16
DIRS=[(10,0),(-10,0),(0,10),(0,-10),(10,10),(10,-10),(-10,10),(-10,-10)]

def plan(net,label,sx,sy,slays,box,W,tlimit=170):
    X0,X1,Y0,Y1=[int(v) for v in box]
    # 合法终点孔: 条目15内 && via_bad_new 0坏 && 距起点>60
    goals=[]; gset=set()
    for yy in range(Y0,Y1,10):
        for xx in range(X0,X1,10):
            if math.hypot(xx-sx,yy-sy)<=60: continue
            if 15 in inF(net,18,float(xx),float(yy)) and not via_bad_new(net,float(xx),float(yy)):
                gset.add((xx,yy)); goals.append((xx,yy))
    if not gset: print(' %s 无合法终点'%label,flush=True); return None
    sc={}; vc={}
    def segok(lay,ax,ay,bx,by):
        k=(lay,round(ax,2),round(ay,2),round(bx,2),round(by,2))
        if k not in sc: sc[k]=seg_ok_fast(net,lay,ax,ay,bx,by,W)
        return sc[k]
    def vOK(x,y):
        if (x,y) not in vc:
            vc[(x,y)]= (x,y) in gset
        return vc[(x,y)]
    dist={}; prev={}; pq=[]
    def h(x,y):
        # 到最近goal粗估: 到box中心方向的欧氏(下界用0亦可, 用到最近采样goal近似)
        return math.hypot(x-sx,y-sy)*0+ min(math.hypot(x-gx,y-gy) for gx,gy in goals[:200])/10.0 if goals else 0
    for lay in slays:
        k=(lay,'S'); dist[k]=0.0; heapq.heappush(pq,(h(sx,sy),k,0.0))
    goal=None; t00=time.time(); ex=0
    while pq:
        if time.time()-t00>tlimit: break
        _f,u,g=heapq.heappop(pq)
        if g>dist.get(u,1e18)+1e-9: continue
        ex+=1; lay,node=u
        if node!='S' and node in gset:
            goal=u; break
        if node=='S': x,y=sx,sy
        else: x,y=node
        # 换层须在合法孔点
        if node!='S' and vOK(int(round(x/10)*10),int(round(y/10)*10)) and (int(round(x/10)*10),int(round(y/10)*10))==(int(x),int(y)):
            for l2 in LAYERS:
                if l2==lay: continue
                v=(l2,node)
                if dist.get(v,1e18)>g+1+1e-9:
                    dist[v]=g+1; prev[v]=u; heapq.heappush(pq,(g+1+h(x,y),v,g+1))
        if node=='S':
            gx,gy=int(round(sx/10)*10),int(round(sy/10)*10)
            cands=[(gx+dx,gy+dy) for dx,dy in DIRS]+[(gx,gy)]; ux,uy=sx,sy
        else:
            cands=[(x+dx,y+dy) for dx,dy in DIRS]; ux,uy=x,y
        for (nx,ny) in cands:
            if not (X0<=nx<X1 and Y0<=ny<Y1): continue
            if not segok(lay,ux,uy,float(nx),float(ny)): continue
            v=(lay,(nx,ny)); ng=g+(1.0 if (nx==ux or ny==uy) else 1.414)
            if dist.get(v,1e18)>ng+1e-9:
                dist[v]=ng; prev[v]=u; heapq.heappush(pq,(ng+h(nx,ny),v,ng))
    print(' %s W=%.0f goal=%s exp=%d'%(label,W,goal,ex),flush=True)
    if not goal: return None
    path=[]; u=goal
    while u is not None: path.append(u); u=prev.get(u)
    path.reverse()
    pts=[]
    for (lay,node) in path:
        if node=='S': pts.append((lay,sx,sy))
        else: pts.append((lay,float(node[0]),float(node[1])))
    runs=[]; vias=[]
    for k in range(1,len(pts)):
        l1,x1,y1=pts[k-1]; l2,x2,y2=pts[k]
        if l1!=l2: vias.append((round(x1,2),round(y1,2))); continue
        if math.hypot(x2-x1,y2-y1)<0.5: continue
        dn=(x2-x1,y2-y1); L=math.hypot(*dn); dn=(dn[0]/L,dn[1]/L)
        if runs and runs[-1][0]==l1 and abs(runs[-1][5]-dn[0])<1e-6 and abs(runs[-1][6]-dn[1])<1e-6 and abs(runs[-1][3]-x1)<1e-6 and abs(runs[-1][4]-y1)<1e-6:
            r=runs[-1]; runs[-1]=(r[0],r[1],r[2],x2,y2,dn[0],dn[1])
        else: runs.append((l1,x1,y1,x2,y2,dn[0],dn[1]))
    changed=True
    while changed and len(runs)>=2:
        changed=False
        for i in range(len(runs)-1):
            a,b=runs[i],runs[i+1]
            if a[0]!=b[0]: continue
            if X.seg_bad(model,net,a[0],a[1],a[2],b[3],b[4],W,extra=EXTRA): continue
            runs=runs[:i]+[(a[0],a[1],a[2],b[3],b[4],a[5],a[6])]+runs[i+2:]; changed=True; break
    ok=True
    for r in runs:
        if X.seg_bad(model,net,r[0],r[1],r[2],r[3],r[4],W,extra=EXTRA): ok=False; print('  SEG BAD',r)
    tx,ty=float(goal[1][0]),float(goal[1][1])
    uniqv=sorted(set(vias+[(tx,ty)]))
    for (vx,vy) in uniqv:
        if via_bad_new(net,vx,vy): ok=False; print('  VIA BAD',(vx,vy),via_bad_new(net,vx,vy)[:2])
        if 15 not in inF(net,18,vx,vy): ok=False; print('  VIA NOT15',(vx,vy))
    for i in range(len(uniqv)):
        for j in range(i+1,len(uniqv)):
            if math.hypot(uniqv[i][0]-uniqv[j][0],uniqv[i][1]-uniqv[j][1])-(VIA_H+VIA_H)/2.0 < X.CLR_HOLE+EXTRA: ok=False; print('  VIA-VIA BAD')
    if not ok: return None
    segs=[(net,r[0],r[1],r[2],r[3],r[4],W) for r in runs]
    for s in segs: print('  L%d W%.0f (%.2f,%.2f)->(%.2f,%.2f)'%(s[1],W,s[2],s[3],s[4],s[5]),flush=True)
    print('  vias:',uniqv,flush=True)
    return {'segs':segs,'vias':[(net,vx,vy) for (vx,vy) in uniqv]}

CL=[
 ('F_6cd1','+VLED',3480.0,-1780.0,[16],(3000,3700,-2300,-1600)),
 ('F_b028','+VLED',3150.0,-1840.0,[1],(3000,3400,-2350,-1700)),
 ('F_53d6','+VLED',3130.0,-1540.0,[1],(2600,3400,-2150,-1400)),
 ('F_3c01','+VLED',3140.0,-1710.0,[1],(2600,3400,-2150,-1550)),
 ('F_8a7a','+VLED',3140.0,-1836.5,[17],(3000,3500,-2350,-1700)),
]
only=sys.argv[1] if len(sys.argv)>1 else None
allsegs=[]; allvias=[]; res={}
for label,net,sx,sy,sl,box in CL:
    if only and label!=only: continue
    got=None
    for W in (20.0,10.0,6.0):
        got=plan(net,label,sx,sy,sl,box,W)
        if got: break
    res[label]=got
    if got:
        allsegs+=got['segs']; allvias+=got['vias']
        for s in got['segs']:
            model['tracks'].append((s[0],int(s[1]),float(s[2]),float(s[3]),float(s[4]),float(s[5]),float(s[6])))
            tb[int(s[1])].append(model['tracks'][-1])
        for (_n,vx,vy) in got['vias']:
            model['vias'].append((_n,float(vx),float(vy),VIA_D)); model['holes'].append((_n,float(vx),float(vy),VIA_H))
    print('---',label,'OK' if got else 'FAIL','---',flush=True)
b2=X.build(snap)
m2={'tracks':[],'pads':b2['pads'],'vias':list(b2['vias']),'holes':list(b2['holes']),'box':b2['box']}
for ln,(n,lay,x1,y1,x2,y2,w) in zip(snap['copper']['lines'], b2['tracks']):
    m2['tracks'].append((n,lay,x1,y1,x2,y2,float(ln.get('lineWidth') or ln.get('width') or 6)))
bad=0
for s in allsegs:
    bb=X.seg_bad(m2,s[0],int(s[1]),float(s[2]),float(s[3]),float(s[4]),float(s[5]),float(s[6]),extra=EXTRA)
    if bb: bad+=1; print(' SEG BAD',s,bb[:2])
uniqv=sorted(set(allvias),key=lambda v:(v[1],v[2]))
for i,a in enumerate(allsegs):
    for b in allsegs[i+1:]:
        if int(a[1])!=int(b[1]): continue
        shared=any(math.hypot(px-qx,py-qy)<=2.0 for (px,py) in [(float(a[2]),float(a[3])),(float(a[4]),float(a[5]))] for (qx,qy) in [(float(b[2]),float(b[3])),(float(b[4]),float(b[5]))])
        if shared: continue
        dd=X.seg_seg((float(a[2]),float(a[3]),float(a[4]),float(a[5])),(float(b[2]),float(b[3]),float(b[4]),float(b[5])))-(float(a[6])+float(b[6]))/2
        if dd < X.CLR_TRK+EXTRA: bad+=1; print(' NEW-NEW',a,b,round(dd,2))
for i in range(len(uniqv)):
    for j in range(i+1,len(uniqv)):
        if math.hypot(uniqv[i][1]-uniqv[j][1],uniqv[i][2]-uniqv[j][2])-(VIA_H+VIA_H)/2.0 < X.CLR_HOLE+EXTRA: bad+=1; print(' VIA-VIA BAD',uniqv[i],uniqv[j])
print('终验 bad=%d segs=%d vias=%d'%(bad,len(allsegs),len(uniqv)))
json.dump({'segs':[list(s) for s in allsegs],'vias':[list(v) for v in uniqv],'bad':bad,'clusters':{k:('OK' if v else 'FAIL') for k,v in res.items()}},open('.work_route_20261205/bridge/B01_SUPERVISOR_r19_plan.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('saved r19 plan')
