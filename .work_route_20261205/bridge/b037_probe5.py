#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-7 补探：R4008既有孔直达/新孔西 + R4029同层新孔扫 + ADDR7北绕。只读。"""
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
fills=FIL.load('.work_route_20261205/dumps_now/B03-7_MEMORY.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def S(net,lay,a,b,c,d,W,model=None):
    return X.seg_bad(model or m,net,lay,a,b,c,d,W,extra=0.5)
def vc(net,x,y,model=None):
    bad=X.via_bad(model or m,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
# R4008 既有孔 (3430,-2208.3)/(3450,-2188.3)/(3370,-2163) 同层HV
print('--- R4008 existing HV ---')
x,y=3410.0,-2285.0
for (vx,vy) in [(3430.0,-2208.3),(3450.0,-2188.3),(3370.0,-2163.0)]:
    print(' via(%.1f,%.1f) HV10=%s|%s VH10=%s|%s HV6=%s|%s'%(vx,vy,
        S('+VLED',2,x,y,vx,y,10.0),S('+VLED',2,vx,y,vx,vy,10.0),
        S('+VLED',2,x,y,x,vy,10.0),S('+VLED',2,x,vy,vx,vy,10.0),
        S('+VLED',2,x,y,vx,y,6.0),S('+VLED',2,vx,y,vx,vy,6.0)))
print('--- R4008 west newholes ---')
hits=[]
for dy in range(-60,61,4):
    for dx in range(-60,1,4):
        if dx==0 and dy==0: continue
        vx,vy=x+dx,y+dy
        if vc('+VLED',vx,vy): continue
        if not inF('+VLED',18,vx,vy): continue
        hv10=S('+VLED',2,x,y,vx,y,10.0) or S('+VLED',2,vx,y,vx,vy,10.0)
        vh10=S('+VLED',2,x,y,x,vy,10.0) or S('+VLED',2,x,vy,vx,vy,10.0)
        hits.append((math.hypot(dx,dy),vx,vy,hv10,vh10))
hits.sort()
for (d,vx,vy,hv10,vh10) in hits[:8]:
    print('  NH(%.1f,%.1f)d=%.1f HV10=%s VH10=%s'%(vx,vy,d,hv10,vh10))
# R4029 同层新孔全扫
print('--- R4029 newhole full ---')
x,y=3410.0,-943.0
hits=[]
for dy in range(-60,61,4):
    for dx in range(-60,61,4):
        if dx==0 and dy==0: continue
        vx,vy=x+dx,y+dy
        if vc('+VLED',vx,vy): continue
        if not inF('+VLED',18,vx,vy): continue
        hv10=S('+VLED',2,x,y,vx,y,10.0) or S('+VLED',2,vx,y,vx,vy,10.0)
        vh10=S('+VLED',2,x,y,x,vy,10.0) or S('+VLED',2,x,vy,vx,vy,10.0)
        if not hv10 or not vh10:
            hits.append((math.hypot(dx,dy),vx,vy,hv10,vh10))
hits.sort()
for (d,vx,vy,hv10,vh10) in hits[:10]:
    print('  NH(%.1f,%.1f)d=%.1f HV10=%s VH10=%s'%(vx,vy,d,hv10,vh10))
if not hits: print('  (none clean, show first 3 dirty)')
# ADDR7 北绕 L18: y=-902.83 全长 + 两端V
mm=dict(m); mm['tracks']=[t for t in m['tracks'] if not (t[0]=='POOL1_OUT_ADDR7' and t[1]==18 and abs(t[2]-762.5481)<0.01)]
print('--- ADDR7 north L18 ---')
for (tag,segs) in [
 ('N30',[(762.55,-932.83,762.55,-902.83),(762.55,-902.83,3446.02,-902.83),(3446.02,-902.83,3446.02,-932.83)]),
 ('N45',[(762.55,-932.83,762.55,-887.83),(762.55,-887.83,3446.02,-887.83),(3446.02,-887.83,3446.02,-932.83)]),
 ('N30-45tail',[(762.55,-932.83,762.55,-902.83),(762.55,-902.83,3416.02,-902.83),(3416.02,-902.83,3446.02,-932.83)]),
]:
    print(tag,[S('POOL1_OUT_ADDR7',18,a,b,c,d,10.0,mm) for (a,b,c,d) in segs])
# 删stub后 L18 剩余 +VLED 链是否仍被ADDR7旧线挡? 旧线删后重测stub邻域
print('--- L18 stub区 (删ADDR7旧线后) ---')
mm2=dict(mm); mm2['tracks']=[t for t in mm['tracks'] if not (t[0]=='+VLED' and t[1]==18 and abs(t[2]-3410.0)<0.01)]
for l in snap['copper']['lines']:
    if (l.get('net') or '')=='+VLED' and l.get('layer')==18 and abs(float(l['startY'])+943.0)<60:
        print(' ',str(l.get('primitiveId') or '')[:16],(round(float(l['startX']),1),round(float(l['startY']),1)),'->',(round(float(l['endX']),1),round(float(l['endY']),1)))
