#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-7 探针14：R4029 西绕经\$2N1446西竖线以西 + 新孔；ADDR7保留主干确认。只读。"""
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
CHAIN=[(3420.0,-943.04,3420.0,-948.35),(3420.0,-948.35,3420.0,-978.4),(3420.0,-948.35,3430.0,-948.35),(3430.0,-948.35,3430.0,-958.4),(3430.0,-958.4,3440.0,-958.4)]
def ischain(t):
    return t[0]=='+VLED' and t[1]==18 and any(abs(t[2]-a)<0.6 and abs(t[3]-b)<0.6 and abs(t[4]-c)<0.6 and abs(t[5]-d)<0.6 for (a,b,c,d) in CHAIN)
m2=dict(m)
m2['vias']=[v for v in m['vias'] if not (v[0]=='+VLED' and abs(v[1]-3430.0)<0.01 and abs(v[2]+1065.0)<0.01)]
m2['holes']=[h for h in m['holes'] if not (h[0]=='+VLED' and abs(h[1]-3430.0)<0.01 and abs(h[2]+1065.0)<0.01)]
m2['tracks']=[t for t in m['tracks'] if not ischain(t)]
fills=FIL.load('.work_route_20261205/dumps_now/B03-7_MEMORY.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def S(net,lay,a,b,c,d,W):
    return X.seg_bad(m2,net,lay,a,b,c,d,W,extra=0.5)
def vc(net,x,y):
    bad=X.via_bad(m2,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
x,y=3410.0,-943.0
print('--- west stubs shorter ---')
for (dx,dy,tag) in [(-12,0,'W12'),(-20,0,'W20'),(-8,-8,'NW'),(0,-12,'N12'),(0,12,'S12')]:
    for W in (10.0,6.0):
        b=S('+VLED',2,x,y,x+dx,y+dy,W)
        print(' ',tag,'W%.0f %s'%(W,'CLEAN' if not b else b))
print('--- diagonal to west holes ---')
for (vx,vy) in [(3370.0,-821.0),(3380.0,-1058.3),(3400.0,-1058.3)]:
    # 三段: stub->(3370附近)->孔
    for (tag,segs) in [
      ('HV',[(x,y,vx,y),(vx,y,vx,vy)]),
      ('VH',[(x,y,x,vy),(x,vy,vx,vy)]),
    ]:
        print(' to(%.1f,%.1f) %s W10=%s'%(vx,vy,tag,[S('+VLED',2,a,b,c,d,10.0) for (a,b,c,d) in segs]))
print('--- west newhole scan (经W12或NW8.5到达再HV) ---')
hits=[]
for dy in range(-120,121,4):
    for dx in range(-120,41,4):
        vx,vy=x+dx,y+dy
        if vc('+VLED',vx,vy): continue
        if not inF('+VLED',18,vx,vy): continue
        # 直连HV/VH/W6
        hv10=S('+VLED',2,x,y,vx,y,10.0) or S('+VLED',2,vx,y,vx,vy,10.0)
        vh10=S('+VLED',2,x,y,x,vy,10.0) or S('+VLED',2,x,vy,vx,vy,10.0)
        hv6=S('+VLED',2,x,y,vx,y,6.0) or S('+VLED',2,vx,y,vx,vy,6.0)
        if not hv10 or not vh10:
            hits.append((math.hypot(dx,dy),vx,vy,'HV10' if not hv10 else '', 'VH10' if not vh10 else '', hv6))
hits.sort()
for (d,vx,vy,a,b,hv6) in hits[:12]:
    print('  NH(%.1f,%.1f)d=%.1f %s%s hv6=%s'%(vx,vy,d,a,b,hv6))
if not hits: print('  (none direct)')
