#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-7 精探：五焊盘坐标/出路 + 两孤立孔 + L18 stub邻域 + ADDR7线几何。只读。"""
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
# 五焊盘
want=['R4029','R4027','R4008','Q14','Q13','Q7']
for c in snap['components']:
    if c.get('designator') in want:
        for p in c.get('pads') or []:
            print(c.get('designator'),'net=%s L%s (%.2f,%.2f) pid=%s'%(p.get('net'),p.get('layer'),float(p['x']),float(p['y']),str(p.get('primitiveId') or '')[:20]))
# +VLED vias 全量
print('--- +VLED vias ---')
for v in snap['copper']['vias']:
    if (v.get('net') or '')=='+VLED':
        print(str(v.get('primitiveId') or '')[:16],(v['x'],v['y']),'fill18=',inF('+VLED',18,float(v['x']),float(v['y'])))
# GND vias 近五焊盘
gnds=[(float(v['x']),float(v['y'])) for v in snap['copper']['vias'] if (v.get('net') or '')=='GND']
PADS=[('R4029_1','+VLED',3410.0,-909.0),('R4027_1','+VLED',3410.0,-1031.0),('R4008_1','+VLED',3410.0,-2251.0),
 ('Q14_2','GND',3602.40,-1252.60),('Q13_2','GND',3602.40,-1374.60),('Q7_2','GND',3602.40,-2106.60)]
# 注: Q14/Q13/Q7 的 GND 焊盘在 x=3602.4 (右脚), 上面 PADMULTI 显示设计位号对应左脚3527.6是信号脚
for (nm,net,x,y) in PADS:
    print('--- %s %s (%.2f,%.2f) ---'%(nm,net,x,y))
    vs=[(float(v['x']),float(v['y'])) for v in snap['copper']['vias'] if (v.get('net') or '')==net]
    near=sorted(vs,key=lambda t: math.hypot(t[0]-x,t[1]-y))[:3]
    for (vx,vy) in near:
        fl={L:inF(net,L,vx,vy) for L in ([18] if net=='+VLED' else [1,15,17])}
        print('  via(%.1f,%.1f)d=%.1f fill=%s HV20=%s|%s VH20=%s|%s HV10=%s|%s'%(
            vx,vy,math.hypot(vx-x,vy-y),fl,
            S(net,2,x,y,vx,y,20.0),S(net,2,vx,y,vx,vy,20.0),
            S(net,2,x,y,x,vy,20.0),S(net,2,x,vy,vx,vy,20.0),
            S(net,2,x,y,vx,y,10.0),S(net,2,vx,y,vx,vy,10.0)))
    print('  exits:',[(tag,W) for tag in ['E','W','N','S','NE','SE','NW','SW'] for W in [20.0]
        if not S(net,2,x,y,x+{'E':60,'W':-60,'N':0,'S':0,'NE':42,'SE':42,'NW':-42,'SW':-42}[tag],
                         y+{'E':0,'W':0,'N':-60,'S':60,'NE':-42,'SE':42,'NW':-42,'SW':42}[tag],W)])
# ADDR7线 ec949b00 几何 + 两端衔接
tr={str(l.get('primitiveId') or ''):l for l in snap['copper']['lines']}
print('ADDR7 line:',tr.get('ec949b00d610f311'))
for l in snap['copper']['lines']:
    x1,y1,x2,y2=float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY'])
    if (l.get('net') or '')=='POOL1_OUT_ADDR7' and math.hypot(x1-3410,y1+943)<160 or ((l.get('net') or '')=='POOL1_OUT_ADDR7' and math.hypot(x2-3410,y2+943)<160):
        print(' ADDR7 near:',str(l.get('primitiveId') or '')[:16],'L%s'%l.get('layer'),(round(x1,1),round(y1,1)),'->',(round(x2,1),round(y2,1)))
# stub e970 邻域 +VLED 线
print('--- +VLED L18 lines near stub (3410..3420,-943) ---')
for l in snap['copper']['lines']:
    if (l.get('net') or '')!='+VLED' or l.get('layer')!=18: continue
    x1,y1,x2,y2=float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY'])
    if math.hypot((x1+x2)/2-3415,(y1+y2)/2+943)<200:
        print(' ',str(l.get('primitiveId') or '')[:16],(round(x1,1),round(y1,1)),'->',(round(x2,1),round(y2,1)),'W',l.get('lineWidth'))
