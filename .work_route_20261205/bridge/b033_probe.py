#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-3 离线探针：Q3009同层引出压孔 + L17短线重叠 + $3N343绕孔。只读不写EDA。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import fills as FIL, exact_clr as X
from shapely.geometry import Point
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
fills=FIL.load('.work_route_20261205/dumps_now/B03-3_MEMORY.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def sb(net,lay,x1,y1,x2,y2,W,model=None):
    return X.seg_bad(model or m,net,lay,x1,y1,x2,y2,W,extra=0.5)
def addseg(model,net,lay,x1,y1,x2,y2,W):
    model=dict(model); model['tracks']=list(model['tracks'])+[(net,lay,x1,y1,x2,y2,W)]; return model
def vb(net,x,y):
    bad=[t for t in X.via_bad(m,net,x,y,r=7.875,extra=0.5) if not (t[0]=='hole' and t[2]<0)]
    for (n,hx,hy,hd) in m['holes']:
        if math.hypot(hx-x,hy-y)-(hd+11.811)/2.0 < 11.8+0.5: bad.append(('hole',n,round(math.hypot(hx-x,hy-y)-(hd+11.811)/2.0,2),0))
    return bad
print('box',m['box'])
# ---- 连通链参考: dec1线两端衔接 ----
for l in snap['copper']['lines']:
    x1,y1,x2,y2=float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY'])
    for (px,py,tag) in [(3680.5807,-1655.3858,'E'),(3500.6511,-1655.3858,'W')]:
        if math.hypot(x1-px,y1-py)<0.6 or math.hypot(x2-px,y2-py)<0.6:
            print('chain',tag,str(l.get('primitiveId') or '')[:16],l.get('net'),'L%s'%l.get('layer'),(round(x1,2),round(y1,2)),'->',(round(x2,2),round(y2,2)),'W',l.get('lineWidth'))
# via附近线
print('--- via(3600,-1638.3) viaBad ---', vb('GND',3600,-1638.3))
for l in snap['copper']['lines']:
    x1,y1,x2,y2=float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY'])
    if abs((y1+y2)/2+1655.3858)<120 and l.get('layer')==2 and not (min(x1,x2)<=3500 and max(x1,x2)>=3680):
        print(' nearL2',str(l.get('primitiveId') or '')[:16],l.get('net'),(round(x1,1),round(y1,1)),'->',(round(x2,1),round(y2,1)))
print('--- Q3009 桥候选 ---')
for W in (20.0,10.0,6.0):
    s1=sb('GND',2,3602.4,-770.63,3600.0,-770.63,W)
    s2=sb('GND',2,3600.0,-770.63,3600.0,-738.3,W)
    print(' W%.0f H=%s V=%s'%(W,s1,s2))
# L17短线修复候选: 同层重叠段 (3602.4,-770.63)->(3600,-770.63)->(3600,-745)
for W in (10.0,6.0):
    s1=sb('GND',17,3602.4,-770.63,3600.0,-770.63,W)
    s2=sb('GND',17,3600.0,-770.63,3600.0,-745.0,W)
    print(' L17 W%.0f H=%s V(overlap)=%s'%(W,s1,s2))
print('hole fill',{L:inF('GND',L,3600,-738.3) for L in [1,15,16,17,18]})
# ---- \$3N343 绕孔候选: 干线 y=-1655.3858, 东端3680.5807 西端3500.6511, 孔(3600,-1638.3) ----
print('--- 343绕线候选 ---')
NET='$3N343'; LAY=2; Y=-1655.3858; XE=3680.5807; XW=3500.6511
OLD='dec1f754e114ac2e'
m2=dict(m); m2['tracks']=[t for t in m['tracks'] if True]
# 先从模型剔除旧线(按坐标匹配)
m2['tracks']=[t for t in m['tracks'] if not (t[0]==NET and t[1]==LAY and abs(t[2]-XE)<0.01 and abs(t[3]-Y)<0.01)]
print('removed',len(m['tracks'])-len(m2['tracks']))
for off in (-60,-50,-40,-30,30,40,50,60):
    yy=Y+off
    segs=[(XE,Y,3700.0-off,Y) if off>0 else (XE,Y,XE-abs(off),Y)]
    # 标准五段: 水平->45->水平->45->水平, 中段水平跨孔x=3600
    x1=XE; 
    # 东侧斜起拐点 x_a, 西侧斜落拐点 x_b
    xa=3680.5807-60; xb=3620.0
    cand=[(NET,LAY,XE,Y,xa,Y,10.0),(NET,LAY,xa,Y,xa+off,yy,10.0),(NET,LAY,xa+off,yy,xb-off,yy,10.0),(NET,LAY,xb-off,yy,xb,Y,10.0),(NET,LAY,xb,Y,XW,Y,10.0)]
    bads=[X.seg_bad(m2,net,lay,a,b,c,d,W,extra=0.5) for (net,lay,a,b,c,d,W) in cand]
    # 同链相邻段共点 NEW-NEW 由seg_bad对m2不查, 无需处理
    print(' off=%+d yy=%.1f bads=%s'%(off,yy,bads))
    if all(not b for b in bads):
        print('  CANDIDATE off',off,cand)
