#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B07b1 r41b：73446c21(520,800)晚近孔全扫 + 151abf20条目48焊盘数复核。只读。"""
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
hx,hy=520.0,800.0
print('--- 73446c21 贴旁短探细扫 ---')
for L in (12,16,20,24,30,40):
    for tag,(tx,ty) in [('E%d'%L,(hx+L,hy)),('W%d'%L,(hx-L,hy)),('S%d'%L,(hx,hy+L)),('N%d'%L,(hx,hy-L))]:
        b=S('+VLED',18,hx,hy,tx,ty,20.0)
        if not b: print('  CLEAN',tag,(tx,ty))
print('--- 既有孔距 ---')
for v in snap['copper']['vias']:
    d=math.hypot(float(v['x'])-hx,float(v['y'])-hy)
    if d<120: print('  via',v.get('net'),(round(float(v['x']),1),round(float(v['y']),1)),'d=%.1f'%d,str(v.get('primitiveId') or '')[:12])
print('--- L18近场线(520,800)周围300 ---')
for l in snap['copper']['lines']:
    if l.get('layer')==18:
        x1,y1,x2,y2=float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY'])
        if min(x1,x2)<830 and max(x1,x2)>210 and min(y1,y2)<1110 and max(y1,y2)>490:
            print('  line',l.get('net'),(round(x1,1),round(y1,1)),'->',(round(x2,1),round(y2,1)),str(l.get('primitiveId') or '')[:12])
print('--- 条目48(151abf20)焊盘计数复核 ---')
vled=[(c.get('designator'),float(p['x']),float(p['y'])) for c in snap['components'] for p in c.get('pads') or [] if (p.get('net') or '')=='+VLED']
for idx in (47,48,49,51):
    (n,l,r,bb)=fills[idx]
    cnt=[nm for (nm,px,py) in vled if FIL.inside([fills[idx]],n,l,px,py)]
    print(' entry%d %s L%s pads=%d %s'%(idx,n,l,len(cnt),cnt[:8]))
for idx in (48,):
    (n,l,r,bb)=fills[idx]
    print(' entry48 bbox',tuple(round(z,1) for z in bb))
