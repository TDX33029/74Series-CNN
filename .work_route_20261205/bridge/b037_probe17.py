#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-7 r29B后：39e77eb5(3380,-1058.3)+R4029焊盘图形触碰全扫。只读。"""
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
tr={str(l.get('primitiveId') or ''):l for l in snap['copper']['lines']}
vi={str(v.get('primitiveId') or ''):v for v in snap['copper']['vias']}
print('39e77eb5 via:',vi.get('39e77eb5cd827923'))
print('--- +VLED lines at (3380,-1058.3) ---')
for l in snap['copper']['lines']:
    if (l.get('net') or '')!='+VLED': continue
    x1,y1,x2,y2=float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY'])
    if math.hypot(x1-3380,y1+1058.3)<3 or math.hypot(x2-3380,y2+1058.3)<3:
        print(' ',str(l.get('primitiveId') or '')[:16],'L%s'%l.get('layer'),(round(x1,1),round(y1,1)),'->',(round(x2,1),round(y2,1)))
print('--- +VLED lines at R4029 pad (3410,-943) cross-layer ---')
for l in snap['copper']['lines']:
    if (l.get('net') or '')!='+VLED': continue
    x1,y1,x2,y2=float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY'])
    if math.hypot(x1-3410,y1+943)<25 or math.hypot(x2-3410,y2+943)<25:
        print(' ',str(l.get('primitiveId') or '')[:16],'L%s'%l.get('layer'),(round(x1,1),round(y1,1)),'->',(round(x2,1),round(y2,1)))
fills=FIL.load('.work_route_20261205/dumps_now/B03-7_MEMORY.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
print('pad fill L18:',inF('+VLED',18,3410,-943),'via3380 fill:',inF('+VLED',18,3380,-1058.3))
def S(net,lay,a,b,c,d,W):
    return X.seg_bad(m,net,lay,a,b,c,d,W,extra=0.5)
print('--- L2 pad->hole(3380,-1058.3) full ---')
x,y=3410.0,-943.0; vx,vy=3380.0,-1058.3
for W in (10.0,6.0):
    print(' HV W%.0f %s|%s VH %s|%s'%(W,S('+VLED',2,x,y,vx,y,W),S('+VLED',2,vx,y,vx,vy,W),
        S('+VLED',2,x,y,x,vy,W),S('+VLED',2,x,vy,vx,vy,W)))
print('--- L18 pad-cross stub (3410,-943)->(3401.5,-951.5) W10: 在L18画同网线? 与ADDR7主干间距 ---')
print(' L18 NW8.5:',S('+VLED',18,x,y,3401.5,-951.5,10.0))
print(' L18 E12:',S('+VLED',18,x,y,3422.0,y,10.0))
print('--- R4029 pad 同层E12后南下贴\$2N1446东 ---')
for ex in (3420.0,3422.0,3424.0):
    print(' ex=%.0f stub=%s Vto-1058=%s'%(ex,S('+VLED',2,x,y,ex,y,10.0),S('+VLED',2,ex,y,ex,-1058.3,10.0)))
