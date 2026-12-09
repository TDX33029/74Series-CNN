#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-8 r31后：Q101新孔位移 + L18 stub链复核 + R175短探。只读。"""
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
def S(net,lay,a,b,c,d,W,model=None):
    return X.seg_bad(model or m,net,lay,a,b,c,d,W,extra=0.5)
def vc(net,x,y,model=None):
    bad=X.via_bad(model or m,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
# Q101 新孔替换扫描: 删旧新孔ade8f53e(3166.5,1692.2)
m2=dict(m); m2['vias']=[v for v in m['vias'] if not (v[0]=='GND' and abs(v[1]-3166.5)<0.01 and abs(v[2]-1692.2)<0.01)]
m2['holes']=[h for h in m['holes'] if not (h[0]=='GND' and abs(h[1]-3166.5)<0.01 and abs(h[2]-1692.2)<0.01)]
# 并删r31的Q101新线(3166.5,1668.2)->(3166.5,1692.2)
m2['tracks']=[t for t in m['tracks'] if not (t[0]=='GND' and t[1]==2 and abs(t[2]-3166.5)<0.01 and abs(t[3]-1668.2)<0.6)]
print('del old:',len(m['tracks'])-len(m2['tracks']))
x,y=3166.50,1668.20
print('--- Q101 replacement newhole ---')
hits=[]
for dy in range(-40,61,4):
    for dx in range(-40,41,4):
        if dx==0 and dy==0: continue
        vx,vy=x+dx,y+dy
        if vc('GND',vx,vy,m2): continue
        fl={L:inF('GND',L,vx,vy) for L in [1,15,17]}
        if not any(fl.values()): continue
        hv20=S('GND',2,x,y,vx,y,20.0,m2) or S('GND',2,vx,y,vx,vy,20.0,m2)
        vh20=S('GND',2,x,y,x,vy,20.0,m2) or S('GND',2,x,vy,vx,vy,20.0,m2)
        hv10=S('GND',2,x,y,vx,y,10.0,m2) or S('GND',2,vx,y,vx,vy,10.0,m2)
        if not hv20 or not vh20 or not hv10:
            hits.append((math.hypot(dx,dy),vx,vy,fl,hv20,vh20,hv10))
hits.sort()
for (d,vx,vy,fl,hv20,vh20,hv10) in hits[:10]:
    print('  NH(%.1f,%.1f)d=%.1f fill=%s HV20=%s VH20=%s HV10=%s'%(vx,vy,d,fl,hv20,vh20,hv10))
print('--- L18 cf81 chain ---')
for l in snap['copper']['lines']:
    if (l.get('net') or '')=='+VLED' and l.get('layer')==18 and abs(float(l['startY'])-1482.96)<80:
        print(' ',str(l.get('primitiveId') or '')[:16],(round(float(l['startX']),1),round(float(l['startY']),1)),'->',(round(float(l['endX']),1),round(float(l['endY']),1)))
print('--- R175 short stubs 12mil ---')
rx,ry=3221.30,1483.00
for (dx,dy,tag) in [(12,0,'E'),(-12,0,'W'),(0,-12,'S'),(0,12,'N'),(8.5,-8.5,'SE'),(8.5,8.5,'NE'),(-8.5,-8.5,'SW'),(-8.5,8.5,'NW')]:
    for W in (10.0,6.0):
        b=S('+VLED',2,rx,ry,rx+dx,ry+dy,W)
        if not b: print(' ',tag,'W%.0f CLEAN'%W)
