#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-7 探针12：R4029 E12+南下+新孔 + ADDR7 L18东端45尾吸附(3446.02,-932.83)含1c5d链在模。只读。"""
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
# 删45ce孔
m2=dict(m); m2['vias']=[v for v in m['vias'] if not (v[0]=='+VLED' and abs(v[1]-3430.0)<0.01 and abs(v[2]+1065.0)<0.01)]
m2['holes']=[h for h in m['holes'] if not (h[0]=='+VLED' and abs(h[1]-3430.0)<0.01 and abs(h[2]+1065.0)<0.01)]
fills=FIL.load('.work_route_20261205/dumps_now/B03-7_MEMORY.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def S(net,lay,a,b,c,d,W,model=None):
    return X.seg_bad(model or m2,net,lay,a,b,c,d,W,extra=0.5)
def vc(net,x,y,model=None):
    bad=X.via_bad(model or m2,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
x,y=3410.0,-943.0
print('--- R4029 E12 stub then south/east ---')
for W in (10.0,6.0):
    s1=S('+VLED',2,x,y,3422.0,y,W)
    print(' stubE12 W%.0f %s'%(W,s1))
    if s1: continue
    for (vx,vy) in [(3440.0,-1068.3),(3430.0,-1065.0),(3380.0,-1058.3)]:
        print('  ->(%.1f,%.1f) V=%s H=%s'%(vx,vy,S('+VLED',2,3422.0,y,3422.0,vy,W),S('+VLED',2,3422.0,vy,vx,vy,W)))
print('--- R4029 newhole via E12 column x=3422 scan ---')
hits=[]
for dy in range(-160,61,4):
    for dx in range(-80,81,4):
        vx,vy=x+dx,y+dy
        if vc('+VLED',vx,vy): continue
        if not inF('+VLED',18,vx,vy): continue
        # E12 -> (3422,y) -> (3422,vy) -> (vx,vy)
        segs=S('+VLED',2,3422.0,y,3422.0,vy,10.0) or S('+VLED',2,3422.0,vy,vx,vy,10.0)
        segs6=S('+VLED',2,3422.0,y,3422.0,vy,6.0) or S('+VLED',2,3422.0,vy,vx,vy,6.0)
        hits.append((math.hypot(dx,dy),vx,vy,segs,segs6))
hits.sort()
for (d,vx,vy,segs,segs6) in hits[:12]:
    print('  NH(%.1f,%.1f)d=%.1f W10=%s W6=%s'%(vx,vy,d,segs,segs6))
print('--- ADDR7 tail with 1c5d in model ---')
mm=dict(m2); mm['tracks']=[t for t in m2['tracks'] if not (t[0]=='POOL1_OUT_ADDR7' and t[1]==18 and abs(t[2]-762.5481)<0.01)]
def SS(a,b,c,d,W=10.0):
    return X.seg_bad(mm,'POOL1_OUT_ADDR7',18,a,b,c,d,W,extra=0.5)
for (tag,segs) in [
 ('main+45tail30吸附',[(762.55,-932.83,3416.02,-932.83),(3416.02,-932.83,3446.02,-962.83),(3446.02,-962.83,3446.02,-932.83)]),
 ('main+45tail16吸附',[(762.55,-932.83,3430.02,-932.83),(3430.02,-932.83,3446.02,-948.85),(3446.02,-948.85,3446.02,-932.83)]),
 ('mainkeep',[(762.55,-932.83,3446.02,-932.83)]),
]:
    print(tag,[SS(a,b,c,d) for (a,b,c,d) in segs])
