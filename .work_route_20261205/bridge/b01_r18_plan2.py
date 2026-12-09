#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 r18 规划2（离线）：8向A* 网格10mil, 线宽 20->10->6 优先, 终点=既有主链孔心(精确)。
逐簇串行入模。输出 B01_SUPERVISOR_r18_plan.json {segs, bad}。
用法: python b01_r18_plan2.py [label]"""
import json, os, sys, math, heapq, time
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT); sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X
from collections import defaultdict

EXTRA=0.5; LAYERS=[1,2,15,16,17,18]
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
BOX=model['box'] or (0,-3228.3465,3937.008,0)
tb=defaultdict(list)
for t in model['tracks']: tb[int(t[1])].append(t)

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

def plan_one(net,label,sx,sy,lay,tx,ty,box,W,tlimit=100):
    X0,X1,Y0,Y1=[int(v) for v in box]
    sc={}
    def segok(ax,ay,bx,by):
        k=(round(ax,2),round(ay,2),round(bx,2),round(by,2))
        if k not in sc: sc[k]=seg_ok_fast(net,lay,ax,ay,bx,by,W)
        return sc[k]
    dist={}; prev={}; pq=[]
    def h(p):
        if p=='S': px,py=sx,sy
        elif p=='T': px,py=tx,ty
        else: px,py=p
        return math.hypot(px-tx,py-ty)/10.0
    dist['S']=0.0; heapq.heappush(pq,(h('S'),'S',0.0))
    goal=False; t00=time.time(); expanded=0
    while pq:
        if time.time()-t00>tlimit: break
        _f,u,g=heapq.heappop(pq)
        if g>dist.get(u,1e18)+1e-9: continue
        expanded+=1
        if u=='T': goal=True; break
        if u=='S': ux,uy=sx,sy
        else: ux,uy=u
        nbrs=[]
        if u=='S':
            gx,gy=int(round(sx/10)*10),int(round(sy/10)*10)
            cands=[(gx+dx,gy+dy) for dx,dy in DIRS]+[(gx,gy)]
        else:
            cands=[(ux+dx,uy+dy) for dx,dy in DIRS]
        for (nx,ny) in cands:
            if not (X0<=nx<X1 and Y0<=ny<Y1): continue
            if not segok(ux,uy,float(nx),float(ny)): continue
            nbrs.append(((nx,ny),X.seg_pt(ux,uy,float(nx),float(ny),ux,uy)*0+ (1.0 if (nx==ux or ny==uy) else 1.414)))
        if math.hypot(ux-tx,uy-ty)<=250.0 and segok(ux,uy,tx,ty):
            nbrs.append(('T',math.hypot(ux-tx,uy-ty)/10.0))
        for v,cost in nbrs:
            ng=g+cost
            if dist.get(v,1e18)>ng+1e-9:
                dist[v]=ng; prev[v]=u; heapq.heappush(pq,(ng+h(v),v,ng))
    if not goal: return None,expanded
    path=[]; u='T'
    while u is not None: path.append(u); u=prev.get(u)
    path.reverse()
    pts=[]
    for p in path:
        if p=='S': pts.append((sx,sy))
        elif p=='T': pts.append((tx,ty))
        else: pts.append((float(p[0]),float(p[1])))
    runs=[]
    for k in range(1,len(pts)):
        x1,y1=pts[k-1]; x2,y2=pts[k]
        if math.hypot(x2-x1,y2-y1)<0.5: continue
        dn=(x2-x1,y2-y1); L=math.hypot(*dn); dn=(dn[0]/L,dn[1]/L)
        if runs and abs(runs[-1][4]-dn[0])<1e-6 and abs(runs[-1][5]-dn[1])<1e-6:
            r=runs[-1]; runs[-1]=(r[0],r[1],x2,y2,dn[0],dn[1])
        else: runs.append((x1,y1,x2,y2,dn[0],dn[1]))
    changed=True
    while changed and len(runs)>=2:
        changed=False
        for i in range(len(runs)-1):
            a,b=runs[i],runs[i+1]
            if X.seg_bad(model,net,lay,a[0],a[1],b[2],b[3],W,extra=EXTRA): continue
            runs=runs[:i]+[(a[0],a[1],b[2],b[3],a[4],a[5])]+runs[i+2:]; changed=True; break
    for r in runs:
        if X.seg_bad(model,net,lay,r[0],r[1],r[2],r[3],W,extra=EXTRA): return None,expanded
    return [(net,lay,r[0],r[1],r[2],r[3],W) for r in runs],expanded

CLUSTERS=[
 ('C1_6cd1','+VLED',3480.0,-1780.0,16,3570.0,-1840.0,(3300,3900,-2000,-1650)),  # 新孔条目22 (备选既有孔3540见下探针已证10mil直压可行, 但孔在小岛; 用新孔)
 ('C2_3c01','+VLED',3130.0,-1710.0,1,3140.0,-2140.0,(3000,3450,-2300,-1550)),
 ('C3_b028','+VLED',3130.0,-1900.0,1,3150.0,-2078.3,(3000,3450,-2250,-1750)),
 ('C4_8a7a','+VLED',3140.0,-1848.3,17,3140.0,-2140.0,(3000,3450,-2300,-1700)),
 ('C5_53d6','+VLED',3180.0,-1548.35,1,3160.0,-1490.0,(3050,3350,-1700,-1350)),
]
only=sys.argv[1] if len(sys.argv)>1 else None
results={}; allsegs=[]; newvias=[]
for label,net,sx,sy,lay,tx,ty,box in CLUSTERS:
    if only and label!=only: continue
    got=None
    for W in (20.0,10.0,6.0):
        t0=time.time(); r,ex=plan_one(net,label,sx,sy,lay,tx,ty,box,W)
        print(' %s L%d W=%.0f -> %s exp=%d t=%.1fs'%(label,lay,W,'OK' if r else 'FAIL',ex,time.time()-t0),flush=True)
        if r: got=r; break
    results[label]=got
    if got:
        allsegs+=got
        if label=='C1_6cd1': newvias.append(['+VLED',tx,ty])
        for s in got:
            model['tracks'].append((s[0],int(s[1]),float(s[2]),float(s[3]),float(s[4]),float(s[5]),float(s[6])))
            tb[int(s[1])].append(model['tracks'][-1])
        for s in got: print('  L%d W%.0f (%.2f,%.2f)->(%.2f,%.2f)'%(s[1],s[6],s[2],s[3],s[4],s[5]),flush=True)
print('=== 终验 segs=%d newvias=%s'%(len(allsegs),newvias))
b2=X.build(snap)
m2={'tracks':[],'pads':b2['pads'],'vias':list(b2['vias']),'holes':list(b2['holes']),'box':b2['box']}
for ln,(n,lay,x1,y1,x2,y2,w) in zip(snap['copper']['lines'], b2['tracks']):
    m2['tracks'].append((n,lay,x1,y1,x2,y2,float(ln.get('lineWidth') or ln.get('width') or 6)))
bad=0
for s in allsegs:
    bb=X.seg_bad(m2,s[0],int(s[1]),float(s[2]),float(s[3]),float(s[4]),float(s[5]),float(s[6]),extra=EXTRA)
    if bb: bad+=1; print(' SEG BAD',s,bb[:2])
for i,a in enumerate(allsegs):
    for b in allsegs[i+1:]:
        if int(a[1])!=int(b[1]): continue
        # 同簇相邻段共点必然相交, 跳过有公共端点(<=2mil)的段对
        shared=False
        for (px,py) in [(float(a[2]),float(a[3])),(float(a[4]),float(a[5]))]:
            for (qx,qy) in [(float(b[2]),float(b[3])),(float(b[4]),float(b[5]))]:
                if math.hypot(px-qx,py-qy)<=2.0: shared=True; break
            if shared: break
        if shared: continue
        dd=X.seg_seg((float(a[2]),float(a[3]),float(a[4]),float(a[5])),(float(b[2]),float(b[3]),float(b[4]),float(b[5])))-(float(a[6])+float(b[6]))/2
        if dd < X.CLR_TRK+EXTRA: bad+=1; print(' NEW-NEW',a,b,round(dd,2))
print('终验 bad=%d'%bad)
json.dump({'segs':[list(s) for s in allsegs],'vias':newvias,'bad':bad,'clusters':{k:('OK' if v else 'FAIL') for k,v in results.items()}},open('.work_route_20261205/bridge/B01_SUPERVISOR_r18_plan.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('saved r18 plan')
