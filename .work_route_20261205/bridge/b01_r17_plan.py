#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 r17 规划（离线）：每簇 = 源点(焊盘中心或既有线端) -> 8向A* -> 终点孔位(落主填充条目)。
约束：新线 seg_bad(extra=0.5) 0坏、新孔 via_bad(r=7.875,extra=0.5)+hole-hole 0坏、孔互距合法。
逐簇串行入模防跨簇互撞。输出 B01_SUPERVISOR_r17_plan.json。
"""
import json, os, sys, math, heapq, time
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT); sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X, fills as FIL
from shapely.geometry import Polygon, Point
from collections import defaultdict

EXTRA=0.5; WNEW=6.0; VIA_R=7.875; VIA_D=15.75; VIA_H=11.811; LAYERS=[1,2,15,16,17,18]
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
fills=FIL.load('.work_route_20261205/dumps_now/B01_SUPERVISOR.json')
def fgeom(i):
    n,l,r,bb=fills[i]
    g=Polygon(r[0], holes=[h for h in r[1:] if len(h)>=3])
    return g.buffer(0) if not g.is_valid else g
FG=[fgeom(i) for i in range(len(fills))]
def inF(net,lay,x,y):
    p=Point(x,y)
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FG[i].contains(p)]
def via_bad_new(net,x,y):
    bad=[t for t in X.via_bad(model,net,x,y,r=VIA_R,extra=EXTRA) if not (t[0]=='hole' and t[2]<0)]
    for (n,hx,hy,hd) in model['holes']:
        if math.hypot(hx-x,hy-y)-(hd+VIA_H)/2.0 < X.CLR_HOLE+EXTRA: bad.append(('hole',n,round(math.hypot(hx-x,hy-y)-(hd+VIA_H)/2.0,1),0))
    return bad
def seg_bad_new(net,lay,x1,y1,x2,y2):
    return X.seg_bad(model,net,lay,x1,y1,x2,y2,WNEW,extra=EXTRA)

DIRS=[(10,0),(-10,0),(0,10),(0,-10),(10,10),(10,-10),(-10,10),(-10,-10)]

def plan(net,label,sx,sy,start_lays,box,target_layer,target_entries):
    X0,X1,Y0,Y1=[int(v) for v in box]; S=10
    goals=set()
    for yy in range(Y0,Y1,S):
        for xx in range(X0,X1,S):
            if math.hypot(xx-sx,yy-sy)<=40: continue
            if any(e in inF(net,target_layer,float(xx),float(yy)) for e in target_entries): goals.add((xx,yy))
    # 合法孔位集合（终点必须是孔，孔须 via_bad_new 0坏）
    goal_vias=set(g for g in goals if not via_bad_new(net,float(g[0]),float(g[1])))
    print(' %s %s goals=%d legalVias=%d'%(net,label,len(goals),len(goal_vias)),flush=True)
    if not goal_vias: return None
    tb=defaultdict(list)
    for t in model['tracks']: tb[t[1]].append(t)
    def seg_ok_fast(lay,ax,ay,bx,by):
        for (n2,l2,tx1,ty1,tx2,ty2,w) in tb.get(lay,()):
            if n2==net: continue
            if max(ax,bx)<min(tx1,tx2)-25 or min(ax,bx)>max(tx1,tx2)+25: continue
            if max(ay,by)<min(ty1,ty2)-25 or min(ay,by)>max(ty1,ty2)+25: continue
            if X.seg_seg((ax,ay,bx,by),(tx1,ty1,tx2,ty2))-(WNEW+w)/2.0 < X.CLR_TRK+EXTRA: return False
        for p in model['pads']:
            if p[0]==net or p[1] not in (0,lay): continue
            if max(ax,bx)<p[2]-p[4]/2-25 or min(ax,bx)>p[2]+p[4]/2+25: continue
            if max(ay,by)<p[3]-p[5]/2-25 or min(ay,by)>p[3]+p[5]/2+25: continue
            if X.seg_pad_dist(p,ax,ay,bx,by,WNEW) < X.CLR_PAD+EXTRA: return False
        for (n2,vx,vy,vd) in model['vias']:
            if n2==net: continue
            if abs(vx-(ax+bx)/2)>130 or abs(vy-(ay+by)/2)>130: continue
            if X.seg_pt(ax,ay,bx,by,vx,vy)-vd/2.0-WNEW/2.0 < X.CLR_VIA+EXTRA: return False
        return min(ax,bx)>=BOX[0]+14.8 and max(ax,bx)<=BOX[2]-14.8 and min(ay,by)>=BOX[1]+14.8 and max(ay,by)<=BOX[3]-14.8
    sc={}; vc={}
    def segok(lay,x1,y1,x2,y2):
        k=(lay,x1,y1,x2,y2)
        if k not in sc: sc[k]=seg_ok_fast(lay,x1,y1,x2,y2)
        return sc[k]
    def vOK(x,y):
        if (x,y) not in vc:
            vc[(x,y)]= (x,y) in goal_vias
        return vc[(x,y)]
    sx10,sy10=int(round(sx/10)*10),int(round(sy/10)*10)
    dist={}; prev={}; pq=[]
    for lay in start_lays:
        dist[(lay,sx10,sy10)]=0.0; heapq.heappush(pq,(0.0,(lay,sx10,sy10)))
    found=None; t0=time.time()
    while pq:
        du,u=heapq.heappop(pq)
        if du!=dist[u]: continue
        lay,x,y=u
        if lay==target_layer and (x,y) in goal_vias and math.hypot(x-sx10,y-sy10)>40:
            found=u; break
        if time.time()-t0>200: break
        # 换层孔：仅当 (x,y) 是合法孔位(落目标条目且via_bad 0坏)时允许换层
        if vOK(x,y):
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
    print('  found=%s t=%.1fs'%(found,time.time()-t0),flush=True)
    if not found: return None
    path=[]; u=found
    while u is not None: path.append(u); u=prev.get(u)
    path.reverse()
    pts=[(lay,float(x),float(y)) for (lay,x,y) in path]
    pts[0]=(pts[0][0],sx,sy)
    runs=[]; vias=[]
    for k in range(1,len(pts)):
        l1,x1,y1=pts[k-1]; l2,x2,y2=pts[k]
        if l1!=l2: vias.append((x1,y1)); continue
        dn=(int(round((x2-x1)/10)),int(round((y2-y1)/10)))
        if runs and runs[-1][0]==l1 and runs[-1][3]==x1 and runs[-1][4]==y1 and runs[-1][5]==dn:
            r=runs[-1]; runs[-1]=(r[0],r[1],r[2],x2,y2,dn)
        else: runs.append((l1,x1,y1,x2,y2,dn))
    changed=True
    while changed and len(runs)>=2:
        changed=False
        for i in range(len(runs)-1):
            a,b=runs[i],runs[i+1]
            if a[0]!=b[0]: continue
            if not (a[3]==b[1] and a[4]==b[2]): continue
            if not seg_bad_new(net,a[0],a[1],a[2],b[3],b[4]):
                runs=runs[:i]+[(a[0],a[1],a[2],b[3],b[4],(0,0))]+runs[i+2:]; changed=True; break
    ok=True
    for r in runs:
        if math.hypot(r[3]-r[1],r[4]-r[2])<1.0 or seg_bad_new(net,r[0],r[1],r[2],r[3],r[4]):
            ok=False; print('  SEG BAD',r,seg_bad_new(net,r[0],r[1],r[2],r[3],r[4])[:3])
    # 终点孔必合法(via_bad_new)且在条目内
    tx,ty=float(found[1]),float(found[2])
    if via_bad_new(net,tx,ty): ok=False; print('  END VIA BAD',via_bad_new(net,tx,ty)[:3])
    if not any(e in inF(net,target_layer,tx,ty) for e in target_entries): ok=False; print('  END NOT IN FILL')
    # 中间换层孔也须合法
    for (vx,vy) in vias:
        if via_bad_new(net,vx,vy): ok=False; print('  MID VIA BAD',(vx,vy),via_bad_new(net,vx,vy)[:3])
    # 已有换层孔含终点孔(ctx)时不重复计数: vias 已含终点(同坐标换层落点), 只查 distinct
    allv=sorted(set(vias+[(tx,ty)]))
    for i in range(len(allv)):
        for j in range(i+1,len(allv)):
            if math.hypot(allv[i][0]-allv[j][0],allv[i][1]-allv[j][1])-(VIA_H+VIA_H)/2.0 < X.CLR_HOLE+EXTRA:
                ok=False; print('  VIA-VIA BAD',allv[i],allv[j])
    if ok:
        for r in runs: print('  L%d (%s,%s)->(%s,%s)'%(r[0],r[1],r[2],r[3],r[4]))
        print('  vias:',vias,'ENDVIA:',(tx,ty))
    return {'label':label,'net':net,'segs':[(net,r[0],r[1],r[2],r[3],r[4]) for r in runs],'vias':[(net,vx,vy) for (vx,vy) in vias]+[(net,tx,ty)]} if ok else None

def main():
    CL=[
      # label, net, sx, sy, start_lays, box, target_layer, target_entries
      # u1024_L1 的 L1 链与已连通链共点 (3570,-200); 脚中心既有线已在共点链上, 只需在共点附近落新孔入条目72
      ('u1024_L1','+5V',3570.0,-200.0,[1],(3300,3900,-900,0),16,[72]),
      ('c90d3','+5V',3500.0,-1978.35,[15],(3250,3900,-2500,-1700),16,[51]),
      ('becc','+5V',3359.1,-1982.6,[16,18],(3100,3900,-2500,-1700),16,[51]),
      ('vled_6cd1','+VLED',3140.0,-1710.0,[16],(3000,3650,-2500,-1400),18,[15]),
      ('vled_3c01','+VLED',3140.0,-1710.0,[1],(3000,3650,-2500,-1400),18,[15]),
      ('vled_7f2f','+VLED',3140.0,-1938.35,[17],(3000,3650,-2600,-1700),18,[15]),
      ('vled_0abb','+VLED',3150.0,-1938.3,[1],(3000,3650,-2600,-1700),18,[15]),
      ('vled_6d8e','+VLED',3180.0,-1548.35,[1],(3000,3650,-2200,-1300),18,[15,17]),
    ]
    only=sys.argv[1] if len(sys.argv)>1 else None
    res={}; allsegs=[]; allvias=[]
    for label,net,sx,sy,sl,box,tl,te in CL:
        if only and label!=only: continue
        r=plan(net,label,sx,sy,sl,box,tl,te)
        res[label]=r
        if r:
            allsegs+=r['segs']; allvias+=r['vias']
            for s in r['segs']: model['tracks'].append((s[0],int(s[1]),float(s[2]),float(s[3]),float(s[4]),float(s[5]),WNEW))
            for (_n,vx,vy) in r['vias']:
                model['vias'].append((_n,float(vx),float(vy),VIA_D)); model['holes'].append((_n,float(vx),float(vy),VIA_H))
        print('---',label,'OK' if r else 'FAIL','---',flush=True)
    # 全量终验（对原始模型 + 新线互撞）
    print('=== 终验 segs=%d vias=%d'%(len(allsegs),len(set(allvias))))
    bad=0
    b2=X.build(snap)
    m2={'tracks':[],'pads':b2['pads'],'vias':list(b2['vias']),'holes':list(b2['holes']),'box':b2['box']}
    for ln,(n,lay,x1,y1,x2,y2,w) in zip(snap['copper']['lines'], b2['tracks']):
        m2['tracks'].append((n,lay,x1,y1,x2,y2,float(ln.get('lineWidth') or ln.get('width') or 6)))
    for s in allsegs:
        bb=X.seg_bad(m2,s[0],int(s[1]),float(s[2]),float(s[3]),float(s[4]),float(s[5]),WNEW,extra=EXTRA)
        if bb: bad+=1; print(' SEG BAD',s,bb[:2])
    saved=model  # 含逐簇入模的新线，供互撞复核
    for i,a in enumerate(allsegs):
        for b in allsegs[i+1:]:
            if a[0]==b[0] or int(a[1])!=int(b[1]): continue
            dd=X.seg_seg((float(a[2]),float(a[3]),float(a[4]),float(a[5])),(float(b[2]),float(b[3]),float(b[4]),float(b[5])))-(WNEW+WNEW)/2
            if dd < X.CLR_TRK+EXTRA: bad+=1; print(' NEW-NEW',a,b,round(dd,2))
    uniqv=sorted(set(allvias),key=lambda v:(v[1],v[2]))
    # 用原始 m2 查孔（新孔互距单查）
    for (_n,vx,vy) in uniqv:
        bb=[t for t in X.via_bad(m2,_n,float(vx),float(vy),r=VIA_R,extra=EXTRA) if not (t[0]=='hole' and t[2]<0)]
        for (hn,hx,hy,hd) in m2['holes']:
            if math.hypot(hx-vx,hy-vy)-(hd+VIA_H)/2.0 < X.CLR_HOLE+EXTRA: bb.append(('hole',hn,0,0))
        if bb: bad+=1; print(' VIA BAD',(_n,vx,vy),bb[:2])
    for i in range(len(uniqv)):
        for j in range(i+1,len(uniqv)):
            if math.hypot(uniqv[i][1]-uniqv[j][1],uniqv[i][2]-uniqv[j][2])-(VIA_H+VIA_H)/2.0 < X.CLR_HOLE+EXTRA:
                bad+=1; print(' VIA-VIA BAD',uniqv[i],uniqv[j])
    print('终验 bad=%d'%bad)
    json.dump({'segs':allsegs,'vias':[list(v) for v in uniqv],'bad':bad,'clusters':{k:('OK' if v else 'FAIL') for k,v in res.items()}},open('.work_route_20261205/bridge/B01_SUPERVISOR_r17_plan.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('saved r17 plan')

if __name__=='__main__': main()
