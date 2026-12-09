#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B07b1 r41探针（离线）：四孤立孔同层L18贴旁引出终验(逐簇入模) + 孔心填充条目点数。只读。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X, fills as FIL
snap=json.load(open('.work_route_20261205/bridge/B07A_POOL2_b1_snap_now.json',encoding='utf-8'))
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
fills=FIL.load('.work_route_20261205/bridge/B07A_POOL2_b1_snap_now.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def S(net,lay,a,b,c,d,W,extra=0.5):
    return X.seg_bad(m,net,lay,a,b,c,d,W,extra=extra)
HOLES=[('1b290740',(848.67,571.0)),('2d75c579',(872.0,316.0)),('73446c21',(520.0,800.0)),('151abf20',(800.0,740.0))]
# L18填充条目焊盘计数(每条目含多少+VLED焊盘投影) - 粗判主条目
vledpads=[(c.get('designator'),float(p['x']),float(p['y'])) for c in snap['components'] for p in c.get('pads') or [] if (p.get('net') or '')=='+VLED']
for pref,(hx,hy) in HOLES:
    e=inF('+VLED',18,hx,hy)
    cnt=None
    if e:
        i0=e[0]; (n,l,r,bb)=fills[i0]
        cnt=sum(1 for (_,px,py) in vledpads if FIL.inside([fills[i0]],n,l,px,py))
    print(pref,'(%.2f,%.2f) fill18=%s pads_in_entry=%s'%(hx,hy,e,cnt))
    # 同层贴旁探针: 孔旁W20四向
    for tag,(tx,ty) in [('E',(hx+40,hy)),('W',(hx-40,hy)),('N',(hx,hy+40)),('S',(hx,hy-40))]:
        print('  %s W20=%.2f %s'%(tag,math.hypot(tx-hx,ty-hy),S('+VLED',18,hx,hy,tx,ty,20.0)))
