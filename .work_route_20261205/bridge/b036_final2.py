#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-6 r28 终验：删7c91229e/a6c819fa + 两新孔直下 + 串行入模。只读。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import fills as FIL, exact_clr as X
snap=json.load(open('.work_route_20261205/bridge/B03-6_MEMORY_snap_now.json',encoding='utf-8'))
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
DEL={'7c91229ecaffa808','a6c819fac3af3191'}
m2=dict(m); m2['tracks']=[t for t in m['tracks'] if not (abs(t[2]-3602.4)<0.01 and t[1]==17 and any(abs(t[3]-yy)<0.01 for yy in (-2420.63,-2542.63)) and str(t[0])=='GND' and abs(float(t[6])-20.0)<0.01)]
print('removed resid stubs:',len(m['tracks'])-len(m2['tracks']))
fills=FIL.load('.work_route_20261205/dumps_now/B03-6_MEMORY.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def vc(mm,net,x,y):
    bad=X.via_bad(mm,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
CL=[
 ('Q3014_nh','GND',[(2,3602.40,-2420.60,3602.40,-2440.60,20.0)],[(3602.4,-2440.6)]),
 ('Q3009_nh','GND',[(2,3602.40,-2542.60,3602.40,-2558.60,20.0)],[(3602.4,-2558.6)]),
]
allok=True
for (label,net,segs,newholes) in CL:
    bads=[]
    for (lay,x1,y1,x2,y2,W) in segs:
        b=X.seg_bad(m2,net,lay,x1,y1,x2,y2,W,extra=0.5)
        if b: bads.append(((lay,x1,y1,x2,y2,W),b))
    for (hx,hy) in newholes:
        b=vc(m2,net,hx,hy)
        if b: bads.append((('HOLE',hx,hy),b))
        print('%s hole(%.1f,%.1f) fill=%s vc=%s'%(label,hx,hy,{L:inF(net,L,hx,hy) for L in [1,15,17]},b))
    print('%s bad=%s'%(label,bads))
    if bads: allok=False
    m2=dict(m2); m2['tracks']=list(m2['tracks'])
    for (lay,x1,y1,x2,y2,W) in segs: m2['tracks'].append((net,lay,x1,y1,x2,y2,W))
    m2['vias']=list(m2['vias']); m2['holes']=list(m2['holes'])
    for (hx,hy) in newholes:
        m2['vias'].append((net,hx,hy,15.75)); m2['holes'].append((net,hx,hy,11.81))
print('ALL_CLEAN=',allok)
