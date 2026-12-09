#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B07b1 r41c：151abf20北向E40后西至J20601条目47的L18走线 + 条目47焊盘复核。只读。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X, fills as FIL
snap=json.load(open('.work_route_20261205/bridge/B07A_POOL2_b1_snap_now.json',encoding='utf-8'))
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
fills=FIL.load('.work_route_20261205/bridge/B07A_POOL2_b1_snap_now.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def S(net,lay,a,b,c,d,W,extra=0.5):
    return X.seg_bad(m,net,lay,a,b,c,d,W,extra=extra)
# J20601 +VLED焊盘坐标
for c in snap['components']:
    if c.get('designator')=='J20601':
        for p in c.get('pads') or []:
            if (p.get('net') or '')=='+VLED':
                print('J20601 +VLED pad pin',p.get('pin'),(round(float(p['x']),2),round(float(p['y']),2)),'L',p.get('layer'))
# 条目48大条目bbox覆盖到(520,800)否(inF点阵)
for (px,py) in [(520,800),(540,780),(500,820),(560,800),(480,800),(490,850),(520,790),(520,810)]:
    print('pt(%d,%d) L18 entries=%s fill47bbox=%s'%(px,py,inF('+VLED',18,px,py),tuple(round(z,1) for z in fills[47][3])))
# 151abf20: 北40到(800,700)后再探西走至x=560 / 南走 / 东走
hx,hy=800.0,740.0
print('--- 151abf20 北后横走 ---')
for ex in (840,860,880):
    for W in (20.0,10.0):
        print(' E%d W%.0f=%s'%(ex,W,S('+VLED',18,hx,hy,ex,hy,W)))
# 151abf20东40后南北
for (ty) in (700,780,820,660):
    print('  (840,740)->(840,%d) %s'%(ty,S('+VLED',18,840,740,840,ty,20.0)))
# 1b290740条目51无焊盘: 需要一条到条目48的L18走线? 先看条目51 bbox与条目48邻接
print('entry51 bbox',tuple(round(z,1) for z in fills[51][3]))
print('entry47 bbox',tuple(round(z,1) for z in fills[47][3]))
# 1b290740(848.67,571) 西40精确终点+网格细扫到条目48点
print('--- 1b290740 向西探 ---')
for (tx,ty) in [(808.67,571),(800,571),(770,571),(800,610),(770,610),(848.67,611),(808.67,611)]:
    print('  ->(%.1f,%.1f) %s inF48=%s'%(tx,ty,S('+VLED',18,848.67,571,tx,ty,20.0),inF('+VLED',18,tx,ty)))
