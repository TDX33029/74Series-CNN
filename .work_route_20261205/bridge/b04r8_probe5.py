#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-8 探针5：R175经E12/SE短探多段 + cf81删后L18链图形。只读。"""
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
def S(net,lay,a,b,c,d,W,model=None):
    return X.seg_bad(model or m,net,lay,a,b,c,d,W,extra=0.5)
x,y=3221.30,1483.00
print('--- via E12 column ---')
for ex in (3233.3,3241.3,3250.0):
    for W in (10.0,6.0):
        s1=S('+VLED',2,x,y,ex,y,W)
        sN=S('+VLED',2,ex,y,ex,y+128,W); sH=S('+VLED',2,ex,y+128,3217.3,y+128,W)
        sS=S('+VLED',2,ex,y,ex,y-268,W)
        print(' ex=%.1f W%.0f stub=%s V_N1611=%s H=%s V_S1215=%s'%(ex,W,s1,sN,sH,sS))
print('--- via SE diag ---')
for (px,py,W) in [(3229.8,1474.5,10.0),(3238.3,1466.0,6.0),(3229.8,1491.5,10.0)]:
    print(' diag to(%.1f,%.1f) W%.0f %s'%(px,py,W,S('+VLED',2,x,y,px,py,W)))
    for (vx,vy) in [(3217.3,1611.0),(3217.3,1215.0)]:
        print('  ->(%.1f,%.1f) HV=%s|%s VH=%s|%s'%(vx,vy,
            S('+VLED',2,px,py,vx,py,W),S('+VLED',2,vx,py,vx,vy,W),
            S('+VLED',2,px,py,px,vy,W),S('+VLED',2,px,vy,vx,vy,W)))
print('--- cf81 del model: L18 chain remainder vs ADDR--- ')
fills=FIL.load('.work_route_20261205/dumps_now/B04R_CONV1-8.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
print('pad fill18:',inF('+VLED',18,x,y))
# 删cf81后, L18链(198a/7520/c7a2/9c4f/bd8c)与焊盘的图形关系: 链起点(3220,1483)距焊盘中心1.3mil
for l in snap['copper']['lines']:
    if str(l.get('primitiveId') or '').startswith(('198aeffc','75208139','c7a2df35','9c4fc660','bd8c0099')):
        print(str(l.get('primitiveId') or '')[:16],(round(float(l['startX']),1),round(float(l['startY']),1)),'->',(round(float(l['endX']),1),round(float(l['endY']),1)))
