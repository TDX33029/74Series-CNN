#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B13 r40b：为何新孔候选全为0 —— 拆vc/seg_kill明细(取R37)。只读。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X
snap=json.load(open('.work_route_20261205/bridge/B13_LUT_REF_snap_now.json',encoding='utf-8'))
for c in snap['components']:
    for p in c.get('pads') or []:
        sh=p.get('shape') or []
        if len(sh)>=3 and isinstance(sh[1],(int,float)) and isinstance(sh[2],(int,float)) and min(sh[1],sh[2])<5 and max(sh[1],sh[2])>=20:
            if str(sh[0]).upper().startswith('OVAL'): p['width']=float(sh[2]); p['height']=float(sh[1])*39.3701
            else: p['width']=float(sh[1])*39.3701; p['height']=float(sh[2])
base=X.build(snap)
keep=[]
for ln,(n,lay,x1,y1,x2,y2,w) in zip(snap['copper']['lines'], base['tracks']):
    if str(ln.get('primitiveId') or '').startswith('50a127cf'): continue
    keep.append((n,lay,x1,y1,x2,y2,float(ln.get('lineWidth') or ln.get('width') or 6)))
m={'tracks':keep,'pads':base['pads'],'vias':list(base['vias']),'holes':list(base['holes']),'box':base['box']}
def S(net,lay,a,b,c,d,W,extra=0.5):
    return X.seg_bad(m,net,lay,a,b,c,d,W,extra=extra)
def vcraw(net,x,y):
    return X.via_bad(m,net,x,y,r=7.875,extra=0.5)
x,y=3603.0,-217.0
print('pad本身via_bad(同心伪报参考):',vcraw('+VLED',x,y)[:6])
for (dx,dy) in [(0,16),(0,20),(0,24),(4,20),(-8,20),(0,-20),(20,0),(-20,0)]:
    vx,vy=x+dx,y+dy
    print('hole(%.0f,%.0f) vc=%s'%(vx,vy,vcraw('+VLED',vx,vy)))
    print('  seg 直连W20 sp=%s'%(S('+VLED',2,x,y,vx,vy,20.0),))
    print('  seg HV W20 %s|%s'%(S('+VLED',2,x,y,vx,y,20.0),S('+VLED',2,vx,y,vx,vy,20.0)))
    print('  seg VH W10 %s|%s'%(S('+VLED',2,x,y,x,vy,10.0),S('+VLED',2,x,vy,vx,vy,10.0)))
# 既有+VLED孔? 板上66孔按网
from collections import Counter
print('vias by net',Counter(v.get('net') for v in snap['copper']['vias']))
print('同y邻近焊盘(本板x=3603列节距?)')
for c in snap['components']:
    for p in c.get('pads') or []:
        if abs(float(p['x'])-3603)<1 and abs(float(p['y'])+217)<200:
            print(' ',c.get('designator'),p.get('net'),(round(float(p['x']),1),round(float(p['y']),1)))
