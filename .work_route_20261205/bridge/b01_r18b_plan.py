#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 r18b（离线）：C2/C4 多层绕行规划。8向A*多层, 换层孔须合法(via_bad_new 0坏且落条目),
终点=主链既有孔精确坐标(压心)或新孔落条目。线宽 10->6 (20已证不通)。逐簇入模。
输出追加到 B01_SUPERVISOR_r18_plan.json 并另存 r18b 明细。"""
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
# 入模 r18 已规划3簇
r18=json.load(open('.work_route_20261205/bridge/B01_SUPERVISOR_r18_plan.json',encoding='utf-8'))
for s in r18['segs']:
    model['tracks'].append((s[0],int(s[1]),float(s[2]),float(s[3]),float(s[4]),float(s[5]),float(s[6])))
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

def plan_multi(net,label,sx,sy,slay,tx,ty,tlayer,box,W,tlimit=150):
    X0,X1,Y0,Y1=[int(v) for v in box]
    sc={}; vc={}
    def segok(lay,ax,ay,bx,by):
        k=(lay,round(ax,2),round(ay,2),round(bx,2),round(by,2))
        if k not in sc: sc[k]=seg_ok_fast(net,lay,ax,ay,bx,by,W)
        return sc[k]
    def vOK(x,y):
        if (x,y) not in vc:
            vc[(x,y)]= (not via_bad_new(net,float(x),float(y))) and bool(inF(net,18,float(x),float(y)))
        return vc[(x,y)]
    dist={}; prev={}; pq=[]
    def h(lay,x,y): return math.hypot(x-tx,y-ty)/10.0
    for lay in slay:
        k=(lay,'S'); dist[k]=0.0; heapq.heappush(pq,(h(lay,sx,sy),k,0.0))
    goal=None; t00=time.time(); ex=0
    while pq:
        if time.time()-t00>tlimit: break
        _f,u,g=heapq.heappop(pq)
        if g>dist.get(u,1e18)+1e-9: continue
        ex+=1
        lay,node=u
        if node!='S' and node!=(tx,ty):
            x,y=node
        elif node==(tx,ty):
            x,y=tx,ty
            if lay==tlayer: goal=u; break
        else:
            x,y=sx,sy
        # 换层(仅当(x,y)是合法孔点: 既有孔压心由T륩 handled; 新孔须vOK; 起点同网端点压孔靠T处理)
        if u[1]!='S' and vOK(int(round(x/10)*10),int(round(y/10)*10)):
            for l2 in LAYERS:
                if l2==lay: continue
                v=(l2,node)
                if dist.get(v,1e18)>g+1+1e-9:
                    dist[v]=g+1; prev[v]=u; heapq.heappush(pq,(g+1+h(l2,x,y),v,g+1))
        # 直达既有孔(同层)
        if math.hypot(x-tx,y-ty)<=250.0 and lay==tlayer and segok(lay,x,y,tx,ty):
            v=(lay,(tx,ty))
            ng=g+math.hypot(x-tx,y-ty)/10.0
            if dist.get(v,1e18)>ng+1e-9:
                dist[v]=ng; prev[v]=u; heapq.heappush(pq,(ng,v,ng))
        # 网格步
        if u[1]=='S':
            gx,gy=int(round(sx/10)*10),int(round(sy/10)*10)
            cands=[(gx+dx,gy+dy) for dx,dy in DIRS]+[(gx,gy)]
            ux,uy=sx,sy
        else:
            cands=[(x+dx,y+dy) for dx,dy in DIRS]; ux,uy=x,y
        for (nx,ny) in cands:
            if not (X0<=nx<X1 and Y0<=ny<Y1): continue
            if not segok(lay,ux,uy,float(nx),float(ny)): continue
            v=(lay,(nx,ny)); ng=g+(1.0 if (nx==ux or ny==uy) else 1.414)
            if dist.get(v,1e18)>ng+1e-9:
                dist[v]=ng; prev[v]=u; heapq.heappush(pq,(ng+h(lay,nx,ny),v,ng))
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
        if l1!=l2: vias.append((x1,y1)); continue
        if math.hypot(x2-x1,y2-y1)<0.5: continue
        dn=(x2-x1,y2-y1); L=math.hypot(*dn); dn=(dn[0]/L,dn[1]/L)
        if runs and runs[-1][0]==l1 and abs(runs[-1][4]-dn[0])<1e-6 and abs(runs[-1][5]-dn[1])<1e-6 and math.hypot(runs[-1][2]-x1,runs[-1][3]-y1)<1e-6:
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
    for (vx,vy) in vias:
        if via_bad_new(net,vx,vy): ok=False; print('  VIA BAD',(vx,vy),via_bad_new(net,vx,vy)[:2])
        if not inF(net,18,vx,vy): ok=False; print('  VIA NOTINFILL',(vx,vy))
    # 新孔互距
    allv=sorted(set(vias))
    for i in range(len(allv)):
        for j in range(i+1,len(allv)):
            if math.hypot(allv[i][0]-allv[j][0],allv[i][1]-allv[j][1])-(VIA_H+VIA_H)/2.0 < X.CLR_HOLE+EXTRA: ok=False; print('  VIA-VIA BAD',allv[i],allv[j])
    if not ok: return None
    segs=[(net,r[0],r[1],r[2],r[3],r[4],W) for r in runs]
    for s in segs: print('  L%d W%.0f (%.2f,%.2f)->(%.2f,%.2f)'%(s[1],W,s[2],s[3],s[4],s[5]),flush=True)
    print('  vias:',vias,flush=True)
    return {'segs':segs,'vias':[(net,vx,vy) for (vx,vy) in vias]}

CL=[
 ('C2_3c01','+VLED',3130.0,-1710.0,[1],3140.0,-2140.0,1,(2950,3700,-2350,-1500)),
 ('C4_8a7a','+VLED',3140.0,-1848.3,[17],3140.0,-2140.0,1,(2950,3700,-2350,-1650)),
]
only=sys.argv[1] if len(sys.argv)>1 else None
allsegs=[]; allvias=[]; res={}
for label,net,sx,sy,sl,tx,ty,tl,box in CL:
    if only and label!=only: continue
    got=None
    for W in (10.0,6.0):
        got=plan_multi(net,label,sx,sy,sl,tx,ty,tl,box,W)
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
# 合并回 r18 plan (含C1新孔去重)
seen=set((v[1],v[2]) for v in r18.get('vias') or [])
merged_segs=[list(s) for s in r18['segs']]+[list(s) for s in allsegs]
merged_vias=[list(v) for v in (r18.get('vias') or [])]
for v in allvias:
    if (v[1],v[2]) not in seen: merged_vias.append(list(v)); seen.add((v[1],v[2]))
# 终验(原始模型+全部新线互撞, 跳共段)
b2=X.build(snap)
m2={'tracks':[],'pads':b2['pads'],'vias':list(b2['vias']),'holes':list(b2['holes']),'box':b2['box']}
for ln,(n,lay,x1,y1,x2,y2,w) in zip(snap['copper']['lines'], b2['tracks']):
    m2['tracks'].append((n,lay,x1,y1,x2,y2,float(ln.get('lineWidth') or ln.get('width') or 6)))
bad=0
for s in merged_segs:
    bb=X.seg_bad(m2,s[0],int(s[1]),float(s[2]),float(s[3]),float(s[4]),float(s[5]),float(s[6]),extra=EXTRA)
    if bb: bad+=1; print(' SEG BAD',s,bb[:2])
for i,a in enumerate(merged_segs):
    for b in merged_segs[i+1:]:
        if int(a[1])!=int(b[1]): continue
        shared=any(math.hypot(px-qx,py-qy)<=2.0 for (px,py) in [(float(a[2]),float(a[3])),(float(a[4]),float(a[5]))] for (qx,qy) in [(float(b[2]),float(b[3])),(float(b[4]),float(b[5]))])
        if shared: continue
        dd=X.seg_seg((float(a[2]),float(a[3]),float(a[4]),float(a[5])),(float(b[2]),float(b[3]),float(b[4]),float(b[5])))-(float(a[6])+float(b[6]))/2
        if dd < X.CLR_TRK+EXTRA: bad+=1; print(' NEW-NEW',a,b,round(dd,2))
print('合并终验 bad=%d segs=%d vias=%d'%(bad,len(merged_segs),len(merged_vias)))
out={'segs':merged_segs,'vias':merged_vias,'bad':bad,'clusters':{**{k:'OK' for k in ['C1_6cd1','C3_b028','C5_53d6']},**{k:('OK' if v else 'FAIL') for k,v in res.items()}}}
json.dump(out,open('.work_route_20261205/bridge/B01_SUPERVISOR_r18_plan.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('saved merged r18 plan')
