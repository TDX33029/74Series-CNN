#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-7 探针8：块A验证(R4027+R4008+三GND+删stub+L1stub) + ADDR7长绕L18远南北 + R4029同层贴线。只读。"""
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
fills=FIL.load('.work_route_20261205/dumps_now/B03-7_MEMORY.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def vc(mm,net,x,y):
    bad=X.via_bad(mm,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
def S(mm,net,lay,a,b,c,d,W):
    return X.seg_bad(mm,net,lay,a,b,c,d,W,extra=0.5)
# 删stub与L1stub+ADDR7旧线(块A模型)
m=dict(m0); m['tracks']=[t for t in m0['tracks'] if not (
 (t[0]=='+VLED' and t[1]==18 and abs(t[2]-3410.0)<0.01) or
 (t[0]=='+VLED' and t[1]==1 and abs(t[2]-3410.0)<0.01) or
 (t[0]=='POOL1_OUT_ADDR7' and t[1]==18 and abs(t[2]-762.5481)<0.01))]
print('model del:',len(m0['tracks'])-len(m['tracks']))
CL=[
 ('R4027','+VLED',[(2,3410.0,-1065.0,3430.0,-1065.0,10.0)],[(3430.0,-1065.0)]),
 ('R4008','+VLED',[(2,3410.0,-2285.0,3370.0,-2285.0,10.0),(2,3370.0,-2285.0,3370.0,-2163.0,10.0)],[]),
 ('Q14','GND',[(2,3602.40,-1252.60,3602.40,-1268.60,20.0)],[(3602.4,-1268.6)]),
 ('Q13','GND',[(2,3602.40,-1374.60,3602.40,-1390.60,20.0)],[(3602.4,-1390.6)]),
 ('Q7','GND',[(2,3602.40,-2106.60,3610.00,-2106.60,20.0),(2,3610.00,-2106.60,3610.00,-2138.30,20.0)],[]),
]
mm=dict(m)
for (label,net,segs,newholes) in CL:
    bads=[]
    for (lay,x1,y1,x2,y2,W) in segs:
        b=S(mm,net,lay,x1,y1,x2,y2,W)
        if b: bads.append(((lay,x1,y1,x2,y2,W),b))
    for (hx,hy) in newholes:
        b=vc(mm,net,hx,hy)
        if b: bads.append((('HOLE',hx,hy),b))
    print(label,'bad=',bads)
    mm=dict(mm); mm['tracks']=list(mm['tracks'])
    for (lay,x1,y1,x2,y2,W) in segs: mm['tracks'].append((net,lay,x1,y1,x2,y2,W))
    mm['vias']=list(mm['vias']); mm['holes']=list(mm['holes'])
    for (hx,hy) in newholes:
        mm['vias'].append((net,hx,hy,15.75)); mm['holes'].append((net,hx,hy,11.81))
# ADDR7 长绕: 西端(762.55,-932.83) 远北 y=-700 或 远南 y=-1160 全长三段
print('--- ADDR7 far detours (删后模型, 含块A新线) ---')
for (tag,segs) in [
 ('N233',[(762.55,-932.83,762.55,-699.83),(762.55,-699.83,3446.02,-699.83),(3446.02,-699.83,3446.02,-932.83)]),
 ('S227',[(762.55,-932.83,762.55,-1159.83),(762.55,-1159.83,3446.02,-1159.83),(3446.02,-1159.83,3446.02,-932.83)]),
 ('S170',[(762.55,-932.83,762.55,-1102.83),(762.55,-1102.83,3446.02,-1102.83),(3446.02,-1102.83,3446.02,-932.83)]),
 ('N170',[(762.55,-932.83,762.55,-762.83),(762.55,-762.83,3446.02,-762.83),(3446.02,-762.83,3446.02,-932.83)]),
]:
    print(tag,[S(mm,'POOL1_OUT_ADDR7',18,a,b,c,d,10.0) for (a,b,c,d) in segs])
# R4029 同层贴线: 沿ADDR7(L2段971b/a842)平行? 查焊盘->孔(3440,-1068.3)经E贴边的两段
print('--- R4029贴线候选 ---')
x,y=3410.0,-943.0
for (tag,segs,W) in [
 ('E12->S->E',[(x,y,3422.0,y),(3422.0,y,3422.0,-1068.3),(3422.0,-1068.3,3440.0,-1068.3)],10.0),
 ('NE45->V->孔',[(x,y,3438.0,-971.0),(3438.0,-971.0,3438.0,-1068.3)],10.0),
]:
    print(tag,[S(mm,'+VLED',2,a,b,c,d,W) for (a,b,c,d) in segs])
