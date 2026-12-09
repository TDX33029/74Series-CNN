#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-8 探针3：R175 多段/既有孔 + R202 stub楔入 + Q99贴旁孔判定。只读。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import fills as FIL, exact_clr as X
snap=json.load(open('.work_route_20261205/bridge/B04R_CONV1-8_snap_now.json',encoding='utf-8'))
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
fills=FIL.load('.work_route_20261205/dumps_now/B04R_CONV1-8.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def S(net,lay,a,b,c,d,W):
    return X.seg_bad(m,net,lay,a,b,c,d,W,extra=0.5)
def vc(net,x,y):
    bad=X.via_bad(m,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
x,y=3221.30,1483.00
print('--- R175 exits ---')
for (dx,dy,tag) in [(60,0,'E'),(-60,0,'W'),(0,-60,'S'),(0,60,'N'),(42,-42,'SE'),(42,42,'NE'),(-42,-42,'SW'),(-42,42,'NW')]:
    for W in (10.0,6.0):
        b=S('+VLED',2,x,y,x+dx,y+dy,W)
        if not b: print(' ',tag,'W%.0f CLEAN'%W)
print('--- R175 to existing +VLED holes HV/VH ---')
vs=[(float(v['x']),float(v['y'])) for v in snap['copper']['vias'] if (v.get('net') or '')=='+VLED']
near=sorted(vs,key=lambda t: math.hypot(t[0]-x,t[1]-y))[:5]
for (vx,vy) in near:
    fl=inF('+VLED',18,vx,vy)
    print(' via(%.1f,%.1f)d=%.1f fill=%s HV10=%s|%s VH10=%s|%s HV6=%s|%s'%(
        vx,vy,math.hypot(vx-x,vy-y),fl,
        S('+VLED',2,x,y,vx,y,10.0),S('+VLED',2,vx,y,vx,vy,10.0),
        S('+VLED',2,x,y,x,vy,10.0),S('+VLED',2,x,vy,vx,vy,10.0),
        S('+VLED',2,x,y,vx,y,6.0),S('+VLED',2,vx,y,vx,vy,6.0)))
print('--- R202 stub check ---')
rx,ry=2985.30,559.00
for (vx,vy) in [(2989.3,539.0),(2985.3,539.0)]:
    print(' NH(%.1f,%.1f) vc=%s segW20diag=%s HV20=%s VH20=%s'%(vx,vy,vc('+VLED',vx,vy),
        S('+VLED',2,rx,ry,vx,vy,20.0),
        S('+VLED',2,rx,ry,vx,ry,20.0) or S('+VLED',2,vx,ry,vx,vy,20.0),
        S('+VLED',2,rx,ry,rx,vy,20.0) or S('+VLED',2,rx,vy,vx,vy,20.0)))
