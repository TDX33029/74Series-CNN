#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B13 r40c：24焊盘东/西20mil新孔逐簇串行入模终验(离线)。只读。"""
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
def vc(net,x,y):
    bad=X.via_bad(m,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
pads=[]
for c in snap['components']:
    for p in c.get('pads') or []:
        if (p.get('net') or '')=='+VLED':
            pads.append((c.get('designator'),float(p['x']),float(p['y'])))
pads.sort(key=lambda t:t[2])
plan=[]
for (nm,x,y) in pads:
    pick=None
    for dx in (20,-20,24,-24,28,-28):
        for W in (20.0,10.0):
            vx,vy=x+dx,y
            if vc('+VLED',vx,vy): continue
            if S('+VLED',2,x,y,vx,vy,W): continue
            pick=(vx,vy,W,dx); break
        if pick: break
    if not pick:
        print(nm,'NO EAST/WEST'); plan.append((nm,None)); continue
    vx,vy,W,dx=pick
    m['tracks'].append(('+VLED',2,x,y,vx,vy,W))
    m['vias'].append(('+VLED',vx,vy,15.75))
    plan.append((nm,(vx,vy,W)))
    print(nm,'(%.1f,%.1f) -> hole (%.1f,%.1f) W%.0f'%(x,y,vx,vy,W))
json.dump(plan,open('.work_route_20261205/bridge/B13_r40c_plan.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('planned',sum(1 for _,p in plan if p),'of',len(plan))
