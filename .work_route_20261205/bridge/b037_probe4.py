#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-7 终验：R4027/R4008新孔 + R4029西绕 + 三GND + stub删除 + ADDR7四段。只读串行入模。"""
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
m0={'tracks':[],'pads':base['pads'],'vias':list(base['vias']),'holes':list(base['holes']),'box':base['box']}
for ln,(n,lay,x1,y1,x2,y2,w) in zip(snap['copper']['lines'], base['tracks']):
    m0['tracks'].append((n,lay,x1,y1,x2,y2,float(ln.get('lineWidth') or ln.get('width') or 6)))
# 删 e970 stub + 6565 L1 stub + ec949 ADDR7(L18)
def notdel(t):
    if t[0]=='+VLED' and t[1]==18 and abs(t[2]-3410.0)<0.01 and abs(t[3]+943.04)<0.01: return False
    if t[0]=='+VLED' and t[1]==1 and abs(t[2]-3410.0)<0.01: return False
    if t[0]=='POOL1_OUT_ADDR7' and t[1]==18 and abs(t[2]-762.5481)<0.01: return False
    return True
m=dict(m0); m['tracks']=[t for t in m0['tracks'] if notdel(t)]
print('deleted from model:',len(m0['tracks'])-len(m['tracks']))
fills=FIL.load('.work_route_20261205/dumps_now/B03-7_MEMORY.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def vc(mm,net,x,y):
    bad=X.via_bad(mm,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
def S(mm,net,lay,a,b,c,d,W):
    return X.seg_bad(mm,net,lay,a,b,c,d,W,extra=0.5)
CL=[
 ('R4027','+VLED',[(2,3410.0,-1065.0,3430.0,-1065.0,10.0)],[(3430.0,-1065.0)]),
 ('R4008','+VLED',[(2,3410.0,-2285.0,3430.0,-2285.0,10.0)],[(3430.0,-2285.0)]),
 ('R4029W','+VLED',[(2,3410.0,-943.0,3390.0,-943.0,10.0),(2,3390.0,-943.0,3390.0,-975.0,10.0),(2,3390.0,-975.0,3370.0,-975.0,10.0)],[(3370.0,-975.0)]),
 ('Q14','GND',[(2,3602.40,-1252.60,3602.40,-1268.60,20.0)],[(3602.4,-1268.6)]),
 ('Q13','GND',[(2,3602.40,-1374.60,3602.40,-1390.60,20.0)],[(3602.4,-1390.6)]),
 ('Q7','GND',[(2,3602.40,-2106.60,3610.00,-2106.60,20.0),(2,3610.00,-2106.60,3610.00,-2138.30,20.0)],[]),
 ('ADDR7','POOL1_OUT_ADDR7',[(18,762.55,-932.83,3400.00,-932.83,10.0),(18,3400.00,-932.83,3446.02,-979.00,10.0),(18,3446.02,-979.00,3446.02,-932.83,10.0)],[]),
]
# ADDR7 改法校验: 中段斜45.12非45 -> 用 (3400,-932.83)->(3446.02,-978.85) dx46.02 dy46.02 =45 若终点(3446.02,-978.85)
CL[-1]=('ADDR7','POOL1_OUT_ADDR7',[(18,762.55,-932.83,3400.00,-932.83,10.0),(18,3400.00,-932.83,3446.02,-978.85,10.0),(18,3446.02,-978.85,3446.02,-932.83,10.0)],[])
allok=True
for (label,net,segs,newholes) in CL:
    bads=[]
    for (lay,x1,y1,x2,y2,W) in segs:
        b=S(m,net,lay,x1,y1,x2,y2,W)
        if b: bads.append(((lay,x1,y1,x2,y2,W),b))
    for (hx,hy) in newholes:
        b=vc(m,net,hx,hy)
        if b: bads.append((('HOLE',hx,hy),b))
        fl={L:inF(net,L,hx,hy) for L in ([18] if net=='+VLED' else [1,15,17])}
        print(' %s hole(%.1f,%.1f) fill=%s vc=%s'%(label,hx,hy,fl,b))
    print('%s bad=%s'%(label,bads))
    if bads: allok=False
    m=dict(m); m['tracks']=list(m['tracks'])
    for (lay,x1,y1,x2,y2,W) in segs: m['tracks'].append((net,lay,x1,y1,x2,y2,W))
    m['vias']=list(m['vias']); m['holes']=list(m['holes'])
    for (hx,hy) in newholes:
        m['vias'].append((net,hx,hy,15.75)); m['holes'].append((net,hx,hy,11.81))
print('ALL_CLEAN=',allok)
