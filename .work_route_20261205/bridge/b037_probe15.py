#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-7 探针15：R4029 NW短引后折线终验 + 删链删孔模型串行。只读。"""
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
CHAIN=[(3420.0,-943.04,3420.0,-948.35),(3420.0,-948.35,3420.0,-978.4),(3420.0,-948.35,3430.0,-948.35),(3430.0,-948.35,3430.0,-958.4),(3430.0,-958.4,3440.0,-958.4)]
def ischain(t):
    return t[0]=='+VLED' and t[1]==18 and any(abs(t[2]-a)<0.6 and abs(t[3]-b)<0.6 and abs(t[4]-c)<0.6 and abs(t[5]-d)<0.6 for (a,b,c,d) in CHAIN)
CHAIN_IDS=[]
tr={str(l.get('primitiveId') or ''):l for l in snap['copper']['lines']}
for pid,l in tr.items():
    t=(l.get('net'),l.get('layer'),float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY']),float(l.get('lineWidth') or 6))
    if ischain(t): CHAIN_IDS.append(pid)
print('chain ids:',[c[:12] for c in CHAIN_IDS])
m2=dict(m)
m2['vias']=[v for v in m['vias'] if not (v[0]=='+VLED' and abs(v[1]-3430.0)<0.01 and abs(v[2]+1065.0)<0.01)]
m2['holes']=[h for h in m['holes'] if not (h[0]=='+VLED' and abs(h[1]-3430.0)<0.01 and abs(h[2]+1065.0)<0.01)]
m2['tracks']=[t for t in m['tracks'] if not ischain(t)]
fills=FIL.load('.work_route_20261205/dumps_now/B03-7_MEMORY.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def S(net,lay,a,b,c,d,W,model=None):
    return X.seg_bad(model or m2,net,lay,a,b,c,d,W,extra=0.5)
def vc(net,x,y,model=None):
    bad=X.via_bad(model or m2,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
x,y=3410.0,-943.0
print('--- NW short stub ---')
for L in (8.5,12.0,17.0,24.0):
    for W in (10.0,6.0):
        print(' NW%.1f W%.0f %s'%(L,W,S('+VLED',2,x,y,x-L,y-L,W)))
print('--- after NW: to holes ---')
# stub终点 p=(3401.5,-951.5) (L=8.5) ; 续: H西/V北/H南 到各孔
P=(3401.5,-951.5)
for (vx,vy) in [(3370.0,-821.0),(3380.0,-1058.3),(3370.0,-975.0)]:
    for (tag,segs) in [
      ('HV',[(P[0],P[1],vx,P[1]),(vx,P[1],vx,vy)]),
      ('VH',[(P[0],P[1],P[0],vy),(P[0],vy,vx,vy)]),
    ]:
        print(' to(%.1f,%.1f) %s W10=%s'%(vx,vy,tag,[S('+VLED',2,a,b,c,d,10.0) for (a,b,c,d) in segs]))
print('--- NW then newhole scan ---')
hits=[]
for dy in range(-120,121,4):
    for dx in range(-120,61,4):
        vx,vy=x+dx,y+dy
        if vc('+VLED',vx,vy): continue
        if not inF('+VLED',18,vx,vy): continue
        hv=S('+VLED',2,P[0],P[1],vx,P[1],10.0) or S('+VLED',2,vx,P[1],vx,vy,10.0)
        vh=S('+VLED',2,P[0],P[1],P[0],vy,10.0) or S('+VLED',2,P[0],vy,vx,vy,10.0)
        if not hv or not vh:
            hits.append((math.hypot(dx,dy),vx,vy,'HV' if not hv else '','VH' if not vh else ''))
hits.sort()
for f in hits[:10]: print('  ',f)
if not hits: print('  (none via NW8.5)')
# 备用: NW24终点
P2=(3386.0,-967.0)
print('--- NW24 stub ---',S('+VLED',2,x,y,P2[0],P2[1],10.0))
for (vx,vy) in [(3370.0,-821.0),(3380.0,-1058.3)]:
    print(' to(%.1f,%.1f) HV=%s VH=%s'%(vx,vy,
        [S('+VLED',2,P2[0],P2[1],vx,P2[1],10.0),S('+VLED',2,vx,P2[1],vx,vy,10.0)],
        [S('+VLED',2,P2[0],P2[1],P2[0],vy,10.0),S('+VLED',2,P2[0],vy,vx,vy,10.0)]))
