#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-8 探针2：Q99/Q101/R175/R202 同层新孔位移 + stub延长定点。只读。"""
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
fills=FIL.load('.work_route_20261205/dumps_now/B04R_CONV1-8.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def S(net,lay,a,b,c,d,W):
    return X.seg_bad(m,net,lay,a,b,c,d,W,extra=0.5)
def vc(net,x,y):
    bad=X.via_bad(m,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
for (nm,net,x,y) in [('Q99','GND',2930.50,480.20),('Q101','GND',3166.50,1668.20),
                     ('R175','+VLED',3221.30,1483.00),('R202','+VLED',2985.30,559.00)]:
    print('--- %s %s (%.2f,%.2f) newhole scan ---'%(nm,net,x,y))
    hits=[]
    for dy in range(-40,41,4):
        for dx in range(-40,41,4):
            if dx==0 and dy==0: continue
            vx,vy=x+dx,y+dy
            if vc(net,vx,vy): continue
            fl={L:inF(net,L,vx,vy) for L in ([18] if net=='+VLED' else [1,15,17])}
            if not any(fl.values()): continue
            hv20=S(net,2,x,y,vx,y,20.0) or S(net,2,vx,y,vx,vy,20.0)
            hv10=S(net,2,x,y,vx,y,10.0) or S(net,2,vx,y,vx,vy,10.0)
            vh20=S(net,2,x,y,x,vy,20.0) or S(net,2,x,vy,vx,vy,20.0)
            if not hv20 or not hv10 or not vh20:
                hits.append((math.hypot(dx,dy),vx,vy,fl,hv20,hv10,vh20))
    hits.sort()
    for (d,vx,vy,fl,hv20,hv10,vh20) in hits[:8]:
        print('  NH(%.1f,%.1f)d=%.1f fill=%s HV20=%s HV10=%s VH20=%s'%(vx,vy,d,fl,hv20,hv10,vh20))
    if not hits: print('  (none)')
