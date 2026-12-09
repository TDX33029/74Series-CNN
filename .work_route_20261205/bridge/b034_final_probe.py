#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-4 终验：五簇(L2同层新孔/压既有孔) + 删两L18 stub(0703/0401)。只读串行入模。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import fills as FIL, exact_clr as X
snap=json.load(open('.work_route_20261205/bridge/B03-4_MEMORY_snap_now.json',encoding='utf-8'))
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
# 删两L18 stub
def notstub(t):
    if t[0]=='+VLED' and t[1]==18 and abs(t[2]-3457.96)<0.01 and abs(t[3]+932.0)<0.6: return False
    if t[0]=='+VLED' and t[1]==18 and abs(t[2]-3457.96)<0.01 and abs(t[3]+810.0)<0.6: return False
    return True
m2=dict(m); m2['tracks']=[t for t in m['tracks'] if notstub(t)]
print('stub del:',len(m['tracks'])-len(m2['tracks']))
fills=FIL.load('.work_route_20261205/dumps_now/B03-4_MEMORY.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def vc(mm,net,x,y):
    bad=X.via_bad(mm,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
def S(mm,net,lay,a,b,c,d,W):
    return X.seg_bad(mm,net,lay,a,b,c,d,W,extra=0.5)
# 焊盘坐标(由lineA端点+探针推断, 现场精确核):
PADS=[('R4026','+VLED',3458.00,-810.00),('R4034','+VLED',3458.00,-932.00),
 ('Q16','GND',3602.40,-770.63),('Q19','GND',3602.40,-1014.63),('Q18','GND',3602.40,-2792.63)]
for (nm,net,x,y) in PADS:
    fl={L:inF(net,L,x,y) for L in ([18] if net=='+VLED' else [1,15,17])}
    # 同层新孔直下候选: 向北/南20-24mil 与 向东/西
    cands=[(x,y-20.0),(x,y+20.0),(x,y-24.0),(x,y+24.0),(x+20.0,y),(x-20.0,y)]
    print('--- %s %s (%.2f,%.2f) fill=%s ---'%(nm,net,x,y,fl))
    for (vx,vy) in cands:
        b=vc(m2,net,vx,vy)
        s20=S(m2,net,2,x,y,vx,vy,20.0); s10=S(m2,net,2,x,y,vx,vy,10.0)
        flh={L:inF(net,L,vx,vy) for L in ([18] if net=='+VLED' else [1,15,17])}
        print('  NH(%.1f,%.1f) fill=%s vc=%s seg20=%s seg10=%s'%(vx,vy,flh,b,s20,s10))
# 既有孔HV候选
print('--- existing holes HV ---')
holesmap={'+VLED':[(3460.0,-778.3),(3458.0,-1054.0)],'GND':[(3600.0,-738.3),(3600.0,-1088.3)]}
for (nm,net,x,y) in PADS:
    for (vx,vy) in holesmap[net]:
        print(' %s->(%.1f,%.1f) HV20=%s|%s VH20=%s|%s'%(nm,vx,vy,
            S(m2,net,2,x,y,vx,y,20.0),S(m2,net,2,vx,y,vx,vy,20.0),
            S(m2,net,2,x,y,x,vy,20.0),S(m2,net,2,x,vy,vx,vy,20.0)))
