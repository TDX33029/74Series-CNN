#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-7 探针11：R4029同层桥到L18链(沿L2)+ADDR7改L2全长扫。只读。"""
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
def S(net,lay,a,b,c,d,W,model=None):
    return X.seg_bad(model or m,net,lay,a,b,c,d,W,extra=0.5)
x,y=3410.0,-943.0
print('--- R4029->既有孔同层 ---')
for (vx,vy) in [(3440.0,-1068.3),(3380.0,-1058.3),(3370.0,-821.0)]:
    print(' via(%.1f,%.1f) HV10=%s|%s VH10=%s|%s diag=%s'%(vx,vy,
        S('+VLED',2,x,y,vx,y,10.0),S('+VLED',2,vx,y,vx,vy,10.0),
        S('+VLED',2,x,y,x,vy,10.0),S('+VLED',2,x,vy,vx,vy,10.0),
        S('+VLED',2,x,y,vx,vy,10.0) if abs(abs(vx-x)-abs(vy-y))<0.6 else None))
print('--- R4029 same-layer 12mil stub sweep ---')
for (dx,dy,tag) in [(12,0,'E'),(-12,0,'W'),(0,-12,'N'),(0,12,'S'),(8.5,-8.5,'NE'),(8.5,8.5,'SE'),(-8.5,-8.5,'NW'),(-8.5,8.5,'SW')]:
    for L in (12.0,):
        b10=S('+VLED',2,x,y,x+dx,y+dy,10.0); b6=S('+VLED',2,x,y,x+dx,y+dy,6.0)
        print(' ',tag,'W10=%s W6=%s'%(b10,b6))
print('--- ADDR7 L2 full-length y scan (三段V-H-V, 删旧L18) ---')
mm=dict(m); mm['tracks']=[t for t in m['tracks'] if not (t[0]=='POOL1_OUT_ADDR7' and t[1]==18 and abs(t[2]-762.5481)<0.01)]
def SS(a,b,c,d):
    return X.seg_bad(mm,'POOL1_OUT_ADDR7',2,a,b,c,d,10.0,extra=0.5)
for yy in range(-1100,-760,20):
    segs=[(762.55,-932.83,762.55,float(yy)),(762.55,float(yy),3446.02,float(yy)),(3446.02,float(yy),3446.02,-932.83)]
    bads=[SS(a,b,c,d) for (a,b,c,d) in segs]
    print(' y=%d clean=%s'%(yy,all(not b for b in bads)), bads if yy%60==0 else '')
