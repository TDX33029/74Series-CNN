#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B07b1 r41d：73446c21西40后折至条目47内干净点 + 151abf20东40南下探针。只读。"""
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
print('--- 73446c21 西探细扫(到480,800) ---')
hx,hy=520.0,800.0
for L in (20,24,28,32,36,40,44,48):
    print(' W%d %s fill=%s'%(L,S('+VLED',18,hx,hy,hx-L,hy,20.0),inF('+VLED',18,hx-L,hy)))
for (tx,ty) in [(480,800),(480,820),(480,780),(460,800),(460,820),(500,800)]:
    print('  ->(%.0f,%.0f) HV=%s VH=%s fill=%s'%(tx,ty,
      S('+VLED',18,hx,hy,tx,hy,20.0) or S('+VLED',18,tx,hy,tx,ty,20.0),
      S('+VLED',18,hx,hy,hx,ty,20.0) or S('+VLED',18,hx,ty,tx,ty,20.0),
      inF('+VLED',18,tx,ty)))
print('--- 151abf20 东40南下/北上探针 ---')
hx,hy=800.0,740.0
for (tx,ty,W) in [(860,740,20.0),(860,780,20.0),(860,820,20.0),(860,700,20.0),(880,740,10.0),(880,780,10.0)]:
    print('  ->(%.0f,%.0f) W%.0f %s fill=%s'%(tx,ty,W,S('+VLED',18,hx,hy,tx,ty,W),inF('+VLED',18,tx,ty)))
