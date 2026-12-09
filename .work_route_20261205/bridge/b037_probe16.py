#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-7 探针16：NW8.5多段贴线扫描(限近域三段) + via-in-pad判定。只读。"""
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
m2={'tracks':[],'pads':base['pads'],'vias':list(base['vias']),'holes':list(base['holes']),'box':base['box']}
for ln,(n,lay,x1,y1,x2,y2,w) in zip(snap['copper']['lines'], base['tracks']):
    m2['tracks'].append((n,lay,x1,y1,x2,y2,float(ln.get('lineWidth') or ln.get('width') or 6)))
CHAIN=[(3420.0,-943.04,3420.0,-948.35),(3420.0,-948.35,3420.0,-978.4),(3420.0,-948.35,3430.0,-948.35),(3430.0,-948.35,3430.0,-958.4),(3430.0,-958.4,3440.0,-958.4)]
def ischain(t):
    return t[0]=='+VLED' and t[1]==18 and any(abs(t[2]-a)<0.6 and abs(t[3]-b)<0.6 and abs(t[4]-c)<0.6 and abs(t[5]-d)<0.6 for (a,b,c,d) in CHAIN)
m2['vias']=[v for v in m2['vias'] if not (v[0]=='+VLED' and abs(v[1]-3430.0)<0.01 and abs(v[2]+1065.0)<0.01)]
m2['holes']=[h for h in m2['holes'] if not (h[0]=='+VLED' and abs(h[1]-3430.0)<0.01 and abs(h[2]+1065.0)<0.01)]
m2['tracks']=[t for t in m2['tracks'] if not ischain(t)]
fills=FIL.load('.work_route_20261205/dumps_now/B03-7_MEMORY.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def S(net,lay,a,b,c,d,W):
    return X.seg_bad(m2,net,lay,a,b,c,d,W,extra=0.5)
def vc(net,x,y):
    bad=X.via_bad(m2,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
x,y=3410.0,-943.0
P=(3401.5,-951.5)
print('via-in-pad at pad centre:',vc('+VLED',x,y),'fill18=',inF('+VLED',18,x,y))
print('via at (3410,-947):',vc('+VLED',3410.0,-947.0))
print('--- three-seg scan from NW end ---')
found=[]
# 中间折点 q 在 x 3360..3460 step10, y -1080..-800 step10; 三段: P->(qx,Py)->(qx,qy)->(vx,qy)或(HV变体) ; 新孔全扫限近
holes_ok=[]
for hy in range(-1030,-860,8):
    for hx in range(3360,3461,8):
        vx,vy=float(hx),float(hy)
        if vc('+VLED',vx,vy): continue
        if not inF('+VLED',18,vx,vy): continue
        holes_ok.append((vx,vy))
print('legal newholes:',len(holes_ok))
for (vx,vy) in holes_ok[:400]:
    for qx in range(3365,3456,5):
        for qy in (P[1], vy, -943.0):
            segs=[(P[0],P[1],float(qx),P[1]),(float(qx),P[1],float(qx),float(qy)),(float(qx),float(qy),vx,vy)]
            # 要求45或正交
            ok=True
            for (a,b,c,d) in segs:
                if not (a==c or b==d or abs(abs(c-a)-abs(d-b))<0.6): ok=False; break
                if S('+VLED',2,a,b,c,d,10.0): ok=False; break
            if ok:
                found.append((math.hypot(vx-x,vy-y),vx,vy,float(qx),float(qy),segs)); break
        if found: break
    if found: break
found.sort()
for f in found[:8]: print(' FOUND',f)
if not found: print(' (none three-seg)')
if not found:
    # 既有孔三段
    found2=[]
    for (vx,vy) in [(3370.0,-821.0),(3380.0,-1058.3),(3440.0,-1068.3),(3370.0,-975.0)]:
        for qx in range(3365,3456,5):
            for qy in range(-1060,-800,10):
                segs=[(P[0],P[1],float(qx),P[1]),(float(qx),P[1],float(qx),float(qy)),(float(qx),float(qy),vx,vy)]
                ok=True
                for (a,b,c,d) in segs:
                    if not (a==c or b==d or abs(abs(c-a)-abs(d-b))<0.6): ok=False; break
                    if S('+VLED',2,a,b,c,d,10.0): ok=False; break
                if ok: found2.append((vx,vy,float(qx),float(qy),segs)); break
            if found2: break
    for f in found2[:8]: print(' FOUND2',f)
    if not found2: print(' (none existing-hole three-seg)')
