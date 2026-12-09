#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-7 探针10：R4029 同层新孔(删45ce后模型) + ADDR7东尾45/短H微调。只读。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import fills as FIL, exact_clr as X
snap=json.load(open('.work_route_20261205/bridge/B03-7_MEMORY_snap_now.json',encoding='utf-8'))
for c in snap['components']:
    for p in c.get('pads') or []:
        sh=p.get('shape') or []
        if len(sh)>=3 and isinstance(sh[1],(int,float)) and isinstance(sh[2],(int,float)) and min(sh[1],sh[2])<5 and max(sh[1],sh[2])>=20:
            if str(sh[0]).upper().startswith('OVAL'): p['width']=float(sh[2]); p['height']=float(sh[1])*39.3701
            else: p['width']=float(sh[1])*39.3701; p['height']=float(sh[2])
base=X.build(snap)
m={'tracks':[],'pads':base['pads'],'vias':list(base['vias']),'holes':list(base['holes']),'box':base['box']}
for ln,(n,lay,x1,y1,x2,y2,w) in zip(snap['copper']['lines'], base['tracks']):
    m['tracks'].append((n,lay,x1,y1,x2,y2,float(ln.get('lineWidth') or ln.get('width') or 6)))
# 模型删 45ce 新孔
m2=dict(m); m2['vias']=[v for v in m['vias'] if not (v[0]=='+VLED' and abs(v[1]-3430.0)<0.01 and abs(v[2]+1065.0)<0.01)]
m2['holes']=[h for h in m['holes'] if not (h[0]=='+VLED' and abs(h[1]-3430.0)<0.01 and abs(h[2]+1065.0)<0.01)]
print('del45ce vias/holes:',len(m['vias'])-len(m2['vias']),len(m['holes'])-len(m2['holes']))
fills=FIL.load('.work_route_20261205/dumps_now/B03-7_MEMORY.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def S(net,lay,a,b,c,d,W,model=None):
    return X.seg_bad(model or m2,net,lay,a,b,c,d,W,extra=0.5)
def vc(net,x,y,model=None):
    bad=X.via_bad(model or m2,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
x,y=3410.0,-943.0
print('--- R4029 exits post-del ---')
for (dx,dy,tag) in [(40,0,'E'),(-40,0,'W'),(0,-40,'N'),(0,40,'S'),(28,-28,'NE'),(28,28,'SE'),(-28,-28,'NW'),(-28,28,'SW')]:
    for W in (10.0,6.0):
        b=S('+VLED',2,x,y,x+dx,y+dy,W)
        if not b: print(' ',tag,'W%.0f CLEAN'%W)
print('--- R4029 newhole scan ---')
hits=[]
for dy in range(-60,61,4):
    for dx in range(-60,61,4):
        if dx==0 and dy==0: continue
        vx,vy=x+dx,y+dy
        if vc('+VLED',vx,vy): continue
        if not inF('+VLED',18,vx,vy): continue
        hv10=S('+VLED',2,x,y,vx,y,10.0) or S('+VLED',2,vx,y,vx,vy,10.0)
        vh10=S('+VLED',2,x,y,x,vy,10.0) or S('+VLED',2,x,vy,vx,vy,10.0)
        hv6=S('+VLED',2,x,y,vx,y,6.0) or S('+VLED',2,vx,y,vx,vy,6.0)
        dg10=S('+VLED',2,x,y,vx,vy,10.0) if abs(abs(vx-x)-abs(vy-y))<0.6 else None
        hits.append((math.hypot(dx,dy),vx,vy,hv10,vh10,hv6,dg10))
hits.sort()
for (d,vx,vy,hv10,vh10,hv6,dg10) in hits[:12]:
    print('  NH(%.1f,%.1f)d=%.1f HV10=%s VH10=%s HV6=%s diag10=%s'%(vx,vy,d,hv10,vh10,hv6,dg10))
print('--- ADDR7 tail variants (L18主干保留到3400, 东尾多种) ---')
mm=dict(m2); mm['tracks']=[t for t in m2['tracks'] if not (t[0]=='POOL1_OUT_ADDR7' and t[1]==18 and abs(t[2]-762.5481)<0.01)]
def SS(a,b,c,d,W=10.0):
    return X.seg_bad(mm,'POOL1_OUT_ADDR7',18,a,b,c,d,W,extra=0.5)
for (tag,segs) in [
 ('tail45-30',[(762.55,-932.83,3416.02,-932.83),(3416.02,-932.83,3446.02,-962.83),(3446.02,-962.83,3446.02,-932.83)]),
 ('tail45-46',[(762.55,-932.83,3400.00,-932.83),(3400.00,-932.83,3446.02,-978.85),(3446.02,-978.85,3446.02,-932.83)]),
 ('tailH45H',[(762.55,-932.83,3420.00,-932.83),(3420.00,-932.83,3446.02,-958.85),(3446.02,-958.85,3446.02,-932.83)]),
 ('keep+nodip',[(762.55,-932.83,3446.02,-932.83)]),
]:
    print(tag,[SS(a,b,c,d) for (a,b,c,d) in segs])
# 1c5d链: (3420,-943)->(3420,-948.4) 与主干y=-932.83 间距? 干线y差10.21+半宽5+3=18.21 -> 间距2.21? 实测0.056mm=2.2mil 是线边距.
# 若主干南移5到-937.83: 距中心(3420,-943)起点5.17? 探
print('--- mainline y micro-shift ---')
for yy in (-932.83,-937.83,-927.83,-942.83):
    print(' y=%.2f main=%s'%(yy,SS(762.55,yy,3446.02,yy)))
