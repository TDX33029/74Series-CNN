#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-7 探针3：同层短引+L18新孔 + stub删除复用方案 + GND三簇定几何。只读。"""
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
PADS=[('R4029_1','+VLED',3410.0,-943.0),('R4027_1','+VLED',3410.0,-1065.0),('R4008_1','+VLED',3410.0,-2285.0)]
for (nm,net,x,y) in PADS:
    print('--- %s ---'%nm)
    # 同层 stub 八方向短探(12/20/30mil, W10)
    for L in (12.0,20.0):
        for (dx,dy,tag) in [(L,0,'E'),(-L,0,'W'),(0,-L,'N'),(0,L,'S')]:
            for W in (10.0,6.0):
                b=S(net,2,x,y,x+dx,y+dy,W)
                if not b: print('  stub %s L=%.0f W%.0f clean'%(tag,L,W))
    # 新孔扫描: 孔合法+落条目22+同层HV/直连
    hits=[]
    for dy in range(-40,41,4):
        for dx in range(-40,41,4):
            if dx==0 and dy==0: continue
            vx,vy=x+dx,y+dy
            if vc(net,vx,vy): continue
            if not inF(net,18,vx,vy): continue
            hv10=S(net,2,x,y,vx,y,10.0) or S(net,2,vx,y,vx,vy,10.0)
            vh10=S(net,2,x,y,x,vy,10.0) or S(net,2,x,vy,vx,vy,10.0)
            d10=S(net,2,x,y,vx,vy,10.0) if abs(abs(vx-x)-abs(vy-y))<0.6 else None
            hits.append((math.hypot(dx,dy),vx,vy,hv10,vh10,d10))
    hits.sort()
    for (d,vx,vy,hv10,vh10,d10) in hits[:8]:
        print('  NH(%.1f,%.1f)d=%.1f HV10=%s VH10=%s diag10=%s'%(vx,vy,d,hv10,vh10,d10))
# stub e970 删除后 L18 链是否仍通: 删stub不影响其余L18链(1c5d/fe5a/5032/15ec/6b25 链 + c4d9链)
# 验: R4029焊盘新孔落条目22后, L18剩余链与条目22连通由填充保证(条目22含16焊盘)
# GND三簇定几何
print('--- GND ---')
for (nm,x,y) in [('Q14_2',3602.40,-1252.60),('Q13_2',3602.40,-1374.60),('Q7_2',3602.40,-2106.60)]:
    hits=[]
    for dy in range(-40,41,4):
        for dx in range(-40,41,4):
            if dx==0 and dy==0: continue
            vx,vy=x+dx,y+dy
            if vc('GND',vx,vy): continue
            fl={L:inF('GND',L,vx,vy) for L in [1,15,17]}
            if not any(fl.values()): continue
            hv20=S('GND',2,x,y,vx,y,20.0) or S('GND',2,vx,y,vx,vy,20.0)
            vh20=S('GND',2,x,y,x,vy,20.0) or S('GND',2,x,vy,vx,vy,20.0)
            hits.append((math.hypot(dx,dy),vx,vy,fl,hv20,vh20))
    hits.sort()
    print(nm)
    for (d,vx,vy,fl,hv20,vh20) in hits[:5]:
        print('  NH(%.1f,%.1f)d=%.1f fill=%s HV20=%s VH20=%s'%(vx,vy,d,fl,hv20,vh20))
# Q7 直达既有孔已证 HV20 干净; 两L17 stub 复用: 与B03-6同型风险 -> 改同层新孔(同上Q14/Q13法)
print('Q7 existing HV20:',S('GND',2,3602.40,-2106.60,3610.0,-2106.60,20.0),S('GND',2,3610.0,-2106.60,3610.0,-2138.30,20.0))
# ADDR7 line ec949b00 删后重绕: 端点吸附 (762.5481,-932.8276) 与 (3446.0212,-932.8276)
# 孔/对象: e970 stub 与 1c5d2350(3420,-943)->(3420,-948.4) 均在L18; 删stub后ADDR7线与谁间距? 探针
mm=dict(m)
mm['tracks']=[t for t in m['tracks'] if not (t[0]=='POOL1_OUT_ADDR7' and t[1]==18 and abs(t[2]-762.5481)<0.01)]
print('--- ADDR7 variants (mm=删旧线) ---')
for (tag,segs) in [
 ('南绕60三段',[(762.55,-932.83,3400.00,-992.83),(3400.00,-992.83,3446.02,-992.83),(3446.02,-992.83,3446.02,-932.83)]),
 ('北绕30三段',[(762.55,-932.83,3400.00,-902.83),(3400.00,-902.83,3446.02,-902.83),(3446.02,-902.83,3446.02,-932.83)]),
 ('南绕15(三段)',[(762.55,-932.83,3400.00,-947.83),(3400.00,-947.83,3446.02,-947.83),(3446.02,-947.83,3446.02,-932.83)]),
]:
    print(tag,[S('POOL1_OUT_ADDR7',2,a,b,c,d,10.0,mm) for (a,b,c,d) in segs])
print('ADDR7 line layer check: ec949b00 layer=18 (见上)')
