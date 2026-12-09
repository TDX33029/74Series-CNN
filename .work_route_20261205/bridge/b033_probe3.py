#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-3 探针3：$3N343 绕线逐段诊断 + Q3009/Q3004/Q3005 GND焊盘全量核查。只读。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X
snap=json.load(open('.work_route_20261205/bridge/B03-3_MEMORY_snap_now.json',encoding='utf-8'))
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
NET='$3N343'; LAY=2; Y=-1655.3858; XE=3680.5807; XW=3500.6511
m2=dict(m); m2['tracks']=[t for t in m['tracks'] if not (t[0]==NET and t[1]==LAY and abs(t[2]-XE)<0.01 and abs(t[4]-XW)<0.01)]
def show(tag,segs,extra=0.0):
    print(tag)
    for (net,lay,a,b,c,d,W) in segs:
        bad=X.seg_bad(m2,net,lay,a,b,c,d,W,extra=extra)
        print('  (%.1f,%.1f)->(%.1f,%.1f) bad=%s'%(a,b,c,d,bad))
for off in [-30,30]:
    yy=Y+off; a=abs(off)
    show('3seg off=%+d'%off,[(NET,LAY,XE,Y,XE-a,yy,10.0),(NET,LAY,XE-a,yy,XW+a,yy,10.0),(NET,LAY,XW+a,yy,XW,Y,10.0)])
# 中段横线不同y全扫(独立L2横线)
print('--- 中段横线y全扫 (x 3530..3650) ---')
for yy in [Y+o for o in range(-50,55,5)]:
    bad=X.seg_bad(m2,NET,LAY,3530.0,yy,3650.0,yy,10.0,extra=0.0)
    print(' y=%.1f bad=%s'%(yy,bad))
# 全部Q3004/Q3005/Q3009 GND焊盘 -> 最近孔逐一探针
print('--- GND焊盘全量 ---')
gnds=[]
for c in snap['components']:
    for p in c.get('pads') or []:
        if (p.get('net') or '')=='GND' and p.get('layer')==2:
            gnds.append((c.get('designator'),p.get('pin'),float(p['x']),float(p['y'])))
print('GND L2 pads:',len(gnds))
for d,pin,x,y in gnds:
    if d in ('Q3009','Q3004','Q3005'):
        print(' ',d,pin,(x,y))
# Q3009 .2 pad primitiveId?
for c in snap['components']:
    if c.get('designator')=='Q3009':
        for p in c.get('pads') or []:
            print('  Q3009 pad',p.get('pin'),p.get('net'),p.get('x'),p.get('y'),'pid',str(p.get('primitiveId') or '')[:16])
# vias GND 近 Q3004/Q3005/Q3009 三焊盘
for (d,x,y) in [('Q3009',3602.4,-770.63),('Q3004',3602.4,-1624.6),('Q3005',3602.4,-1694.6)]:
    near=[]
    for v in snap['copper']['vias']:
        if (v.get('net') or '')=='GND':
            dd=math.hypot(float(v['x'])-x,float(v['y'])-y)
            if dd<260: near.append((round(dd,1),v['x'],v['y']))
    print(d,'near GND vias',sorted(near)[:6])
