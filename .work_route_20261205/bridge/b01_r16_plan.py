#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 r16 规划器（离线）：为每条未连对象找「桥」：自源端点出发，同层直线/折线(45deg)
落入主填充分量内部的合法终点；换层时新孔必须落在该层填充条目内（孔心+环在铜里）。
约束：X.seg_bad/via_bad(extra=1.0, 新孔 dia=15.8/hole=11.8) 全 0 坏才出计划。
源簇表 SRC: 每簇 = (label, net, 源层, 源点, 目标层集合, 搜索框)
输出: B01_SUPERVISOR_r16_plan.json {segs, vias}
"""
import json, os, sys, math, heapq, time
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT); sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X, fills as FIL
from collections import defaultdict

EXTRA=1.0; WNEW=6.0; LAYERS=[1,2,15,16,17,18]
VIA_R=15.75/2.0; VIA_HOLE=11.811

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
# 主填充条目：按焊盘计数最大的条目（已有判定）
from collections import Counter
def pad_counts(net):
    cnt=Counter()
    for c in snap['components']:
        for p in c.get('pads') or []:
            if (p.get('net') or '')!=net: continue
            x,y=float(p['x']),float(p['y'])
            for i,(fn,fl,r,bb) in enumerate(fills):
                if fn==net and FIL.inside([(fn,fl,r,bb)],net,fl,x,y): cnt[i]+=1
    return cnt
MAINFILL={}
for net in ['+5V','GND','+VLED']:
    cnt=pad_counts(net)
    MAINFILL[net]=sorted(cnt.items(),key=lambda kv:-kv[1])[:6]
    print(net,'fill pad-counts top:',MAINFILL[net],flush=True)

def ents_of(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]

def via_ok_new(net,x,y):
    # 用 via_bad 但替换半径: 近似用 extra 调整：新孔r=7.875 与默认一致，孔距用15.75/11.81替换
    # X.via_bad 的 holes 项用 (hd+11.811)/2 + CLR_HOLE；新孔钻孔11.81 与既有近似一致，直接用 r=7.875
    bad=X.via_bad(model,net,x,y,r=VIA_R,extra=EXTRA)
    return [t for t in bad if not (t[0]=='hole' and t[2]<0)]

def seg_ok(net,lay,x1,y1,x2,y2):
    if math.hypot(x2-x1,y2-y1)<1.0: return False
    return not X.seg_bad(model,net,lay,x1,y1,x2,y2,WNEW,extra=EXTRA)

DIRS=[(10,0),(-10,0),(0,10),(0,-10),(10,10),(10,-10),(-10,10),(-10,-10)]

def plan_cluster(net,label,sx,sy,start_lays,box,target_fills=None):
    """多层A*：起点 sx,sy 于 start_lays（单层或列表）；终点 = 目标填充条目格点（距起点>40）。
       换层孔必须 vx,vy 满足 via_ok_new 且 落在某目标条目内（孔心）。"""
    X0,X1,Y0,Y1=[int(v) for v in box]
    S=10
    # 构建 goal 格点集（按条目）
    goals=defaultdict(set)
    if target_fills is None:
        target_fills=[i for i,_c in MAINFILL[net]]
    goal_entry={}
    for mi in target_fills:
        lay=fills[mi][1]
        for yy in range(Y0,Y1,S):
            for xx in range(X0,X1,S):
                if math.hypot(xx-sx,yy-sy)<=40: continue
                if mi in ents_of(net,lay,xx,yy):
                    goals[lay].add((xx,yy)); goal_entry[(lay,xx,yy)]=mi
    if not any(goals.values()):
        print(' %s %s: 无目标格点'%(net,label),flush=True); return None
    # 本层轨道索引
    tb=defaultdict(list)
    for t in model['tracks']: tb[t[1]].append(t)
    def seg_ok_fast(n_,lay,ax,ay,bx,by):
        for (n2,l2,tx1,ty1,tx2,ty2,w) in tb.get(lay,()):
            if n2==n_: continue
            if max(ax,bx)<min(tx1,tx2)-25 or min(ax,bx)>max(tx1,tx2)+25: continue
            if max(ay,by)<min(ty1,ty2)-25 or min(ay,by)>max(ty1,ty2)+25: continue
            if X.seg_seg((ax,ay,bx,by),(tx1,ty1,tx2,ty2))-(WNEW+w)/2.0 < X.CLR_TRK+EXTRA: return False
        for p in model['pads']:
            if p[0]==n_ or p[1] not in (0,lay): continue
            if max(ax,bx)<p[2]-p[4]/2-25 or min(ax,bx)>p[2]+p[4]/2+25: continue
            if max(ay,by)<p[3]-p[5]/2-25 or min(ay,by)>p[3]+p[5]/2+25: continue
            if X.seg_pad_dist(p,ax,ay,bx,by,WNEW) < X.CLR_PAD+EXTRA: return False
        for (n2,vx,vy,vd) in model['vias']:
            if n2==n_: continue
            if abs(vx-(ax+bx)/2)>130 or abs(vy-(ay+by)/2)>130: continue
            if X.seg_pt(ax,ay,bx,by,vx,vy)-vd/2.0-WNEW/2.0 < X.CLR_VIA+EXTRA: return False
        return min(ax,bx)>=BOX[0]+14.8 and max(ax,bx)<=BOX[2]-14.8 and min(ay,by)>=BOX[1]+14.8 and max(ay,by)<=BOX[3]-14.8
    vc={}; sc={}
    def viaok(x,y):
        if (x,y) not in vc:
            lays=[L for L in LAYERS if ents_of(net,L,x,y)]
            vc[(x,y)]= (not via_ok_new(net,x,y)) and bool(lays)
        return vc[(x,y)]
    def segok(lay,x1,y1,x2,y2):
        k=(lay,x1,y1,x2,y2)
        if k not in sc: sc[k]=seg_ok_fast(net,lay,x1,y1,x2,y2)
        return sc[k]
    sx10,sy10=int(round(sx/10)*10),int(round(sy/10)*10)
    dist={}; prev={}; pq=[]
    for lay in start_lays:
        dist[(lay,sx10,sy10)]=0.0; heapq.heappush(pq,(0.0,(lay,sx10,sy10)))
    found=None; t0=time.time()
    def heur(x,y):
        # 到最近目标格的欧氏(粗略: 到 box 内最近 goal 采样点)——简化用 0 (Dijkstra) 但限 box
        return 0.0
    while pq:
        du,u=heapq.heappop(pq)
        if du!=dist[u]: continue
        lay,x,y=u
        if (x,y) in goals.get(lay,()) and math.hypot(x-sx10,y-sy10)>40:
            found=u; break
        if time.time()-t0>240: break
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
    print(' %s %s found=%s entry=%s t=%.1fs'%(net,label,found,goal_entry.get(found) if found else None,time.time()-t0),flush=True)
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
    # 合并共线/同向简化 + exact 终验
    changed=True
    while changed and len(runs)>=2:
        changed=False
        for i in range(len(runs)-1):
            a,b=runs[i],runs[i+1]
            if a[0]!=b[0]: continue
            if not (a[3]==b[1] and a[4]==b[2]): continue
            if seg_ok(net,a[0],a[1],a[2],b[3],b[4]):
                runs=runs[:i]+[(a[0],a[1],a[2],b[3],b[4],(0,0))]+runs[i+2:]; changed=True; break
    ok=True
    for r in runs:
        if not seg_ok(net,r[0],r[1],r[2],r[3],r[4]): ok=False; print('  seg BAD L%d %s'%(r[0],r))
    for (vx,vy) in vias:
        if via_ok_new(net,vx,vy): ok=False; print('  via BAD',(vx,vy),via_ok_new(net,vx,vy)[:2])
    # 孔互距
    for i in range(len(vias)):
        for j in range(i+1,len(vias)):
            d=math.hypot(vias[i][0]-vias[j][0],vias[i][1]-vias[j][1])
            if d-(VIA_HOLE+11.811)/2.0 < X.CLR_HOLE+EXTRA: ok=False; print('  via-via BAD',vias[i],vias[j],d)
    if ok:
        for r in runs: print('  L%d (%s,%s)->(%s,%s)'%(r[0],r[1],r[2],r[3],r[4]))
        print('  vias:',vias,'entry:',goal_entry.get(found))
    return {'label':label,'net':net,'segs':[(net,r[0],r[1],r[2],r[3],r[4]) for r in runs],'vias':[(net,vx,vy) for (vx,vy) in vias],'goal_entry':goal_entry.get(found)} if ok else None

def main():
    CLUSTERS=[
        # label, net, sx, sy, start_lays, box
        ('90d3_L15','+5V',3500.0,-1978.35,[15,16,2],(3250,3900,-2300,-1600)),
        ('becc_L18','+5V',3359.1,-1982.6,[18,16,2],(3100,3900,-2300,-1600)),
        ('u1024_13','+5V',3359.1,-247.0,[16,2,1],(3200,3900,-800,0)),
        ('u1024_15','+5V',3359.1,-447.0,[16,2,1],(3200,3900,-900,-100)),
        ('vled_6cd1','+VLED',3140.0,-1710.0,[16,18,1],(3000,3600,-2200,-1300)),
        ('vled_3c01','+VLED',3140.0,-1710.0,[1,18],(3000,3600,-2200,-1300)),
        ('vled_7f2f','+VLED',3140.0,-1938.35,[17,18,1],(3000,3600,-2400,-1600)),
        ('vled_0abb','+VLED',3150.0,-1938.3,[1,18],(3000,3600,-2400,-1600)),
        ('vled_6d8e','+VLED',3180.0,-1548.35,[1,18],(3000,3600,-2000,-1200)),
    ]
    only=sys.argv[1] if len(sys.argv)>1 else None
    allsegs=[]; allvias=[]; results={}
    for label,net,sx,sy,sl,box in CLUSTERS:
        if only and label!=only: continue
        r=plan_cluster(net,label,sx,sy,sl,box)
        results[label]=r
        if r:
            allsegs+=r['segs']; allvias+=r['vias']
            # 逐簇入模（防跨簇互撞）
            for s in r['segs']: model['tracks'].append((s[0],int(s[1]),float(s[2]),float(s[3]),float(s[4]),float(s[5]),WNEW))
            for (_n,vx,vy) in r['vias']:
                model['vias'].append((_n,float(vx),float(vy),15.75)); model['holes'].append((_n,float(vx),float(vy),VIA_HOLE))
            # 去重复孔与互距<门槛的后追加
            pass
        print('---',label,'done---',flush=True)
    # 全量终验
    print('=== 全量终验 segs=%d vias=%d'%(len(allsegs),len(set(allvias))))
    bad=0
    base2=json.load(open(SNAP,encoding='utf-8')); fix2(base2); b2=X.build(base2)
    m2={'tracks':[],'pads':b2['pads'],'vias':list(b2['vias']),'holes':list(b2['holes']),'box':b2['box']}
    for ln,(n,lay,x1,y1,x2,y2,w) in zip(base2['copper']['lines'], b2['tracks']):
        m2['tracks'].append((n,lay,x1,y1,x2,y2,float(ln.get('lineWidth') or ln.get('width') or 6)))
    for s in allsegs:
        bb=X.seg_bad(m2,s[0],int(s[1]),float(s[2]),float(s[3]),float(s[4]),float(s[5]),WNEW,extra=EXTRA)
        # 新线对新线同层互撞需另查：与已入模新线比对（逐簇入模下用 m2 含新线时查）
        if bb: bad+=1; print(' SEG BAD',s,bb[:2])
    # 新线互撞
    for i,a in enumerate(allsegs):
        for b in allsegs[i+1:]:
            if a[0]==b[0] or int(a[1])!=int(b[1]): continue
            dd=X.seg_seg((float(a[2]),float(a[3]),float(a[4]),float(a[5])),(float(b[2]),float(b[3]),float(b[4]),float(b[5])))-(WNEW+WNEW)/2
            if dd < X.CLR_TRK+EXTRA: bad+=1; print(' NEW-NEW clash',a,b,round(dd,2))
    uniqv=sorted(set(allvias))
    for (_n,vx,vy) in uniqv:
        bb=[t for t in X.via_bad(m2,_n,float(vx),float(vy),r=VIA_R,extra=EXTRA) if not (t[0]=='hole' and t[2]<0)]
        if bb: bad+=1; print(' VIA BAD',(_n,vx,vy),bb[:2])
    for i in range(len(uniqv)):
        for j in range(i+1,len(uniqv)):
            d=math.hypot(uniqv[i][1]-uniqv[j][1],uniqv[i][2]-uniqv[j][2])
            if d-(VIA_HOLE+11.811)/2.0 < X.CLR_HOLE+EXTRA: bad+=1; print(' VIA-VIA BAD',uniqv[i],uniqv[j],round(d,1))
    print('终验 bad=%d'%bad)
    json.dump({'segs':allsegs,'vias':[list(v) for v in uniqv],'bad':bad},open('.work_route_20261205/bridge/B01_SUPERVISOR_r16_plan.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('saved r16 plan')

if __name__=='__main__': main()
