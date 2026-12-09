#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B12-3 r36b：ADDR13南偏d=5..9 + 尾斜长度T细扫(命中既有端点),删现3段模型,只读。"""
import json, os, sys
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X
snap=json.load(open('.work_route_20261205/bridge/B12-3_HOSTIO_snap_now.json',encoding='utf-8'))
for c in snap['components']:
    for p in c.get('pads') or []:
        sh=p.get('shape') or []
        if len(sh)>=3 and isinstance(sh[1],(int,float)) and isinstance(sh[2],(int,float)) and min(sh[1],sh[2])<5 and max(sh[1],sh[2])>=20:
            if str(sh[0]).upper().startswith('OVAL'): p['width']=float(sh[2]); p['height']=float(sh[1])*39.3701
            else: p['width']=float(sh[1])*39.3701; p['height']=float(sh[2])
base=X.build(snap)
NEWADDR=[(2493.474,-1447.036,2520.474,-1420.036),(2520.474,-1420.036,3434.071,-1420.036),(3434.071,-1420.036,3461.071,-1447.036)]
def isnew(l):
    try: a=(float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY']))
    except Exception: return False
    return (l.get('net') or '')=='ADDR13' and l.get('layer')==18 and any(abs(a[0]-n[0])<0.6 and abs(a[1]-n[1])<0.6 and abs(a[2]-n[2])<0.6 and abs(a[3]-n[3])<0.6 for n in NEWADDR)
keep=[]
for ln,(n,lay,x1,y1,x2,y2,w) in zip(snap['copper']['lines'], base['tracks']):
    if isnew(ln): continue
    keep.append((n,lay,x1,y1,x2,y2,float(ln.get('lineWidth') or ln.get('width') or 6)))
m={'tracks':keep,'pads':base['pads'],'vias':list(base['vias']),'holes':list(base['holes']),'box':base['box']}
def S(pts,extra):
    return [X.seg_bad(m,'ADDR13',18,pts[i][0],pts[i][1],pts[i+1][0],pts[i+1][1],10.0,extra=extra) for i in range(len(pts)-1)]
Ax,Ay=2493.474,-1447.036; Bx,By=3461.071,-1447.036; hx=3420.0
# 既有续线 06db.. (3434.07,-1420.04)->(3474.63,-1460.6) 尾斜线本体; 新线应"命中"既有顶点(3474.63,-1460.6)或(3434.07,-1420.04)
print('ADDR10 east via(3451.47,-1470.20) ADDR10 line y=-1470.20 B=(3461.07,-1447.04)')
for d in (5,6,7,8,9):
    for T in (12,16,20,24,27,30,34,40,50,80,120):
        pts=[(Ax,Ay),(hx-d,Ay),(hx,Ay-d),(hx+d,Ay-d),(hx+d+T,Ay-d+T),(Bx,By)]
        b=S(pts,0.5)
        tag='CLEAN' if not any(b) else ''
        if tag or T in (20,30):
            print(' d=%d T=%d %s %s tail=(%.2f,%.2f)'%(d,T,b,tag,hx+d+T,Ay-d+T))
print('--- 命中既有顶点(3474.63,-1460.6): 主段y下挑---')
for d in (5,6,7,8,9):
    # (hx-d,Ay)->(hx,Ay-d)->(hx+d?..) 直接斜到(3474.63,-1460.6): 斜段 dx=54.63?? 非45 -> 两斜: (hx,Ay-d)->(hx+d? ) 需45
    # 做法: (hx-d,Ay) 斜 (hx,Ay-d) 横到 (3474.63-d,-1460.6+d via 45: 横段终点 x=3474.63-d, y=Ay-d) 斜至顶点
    pts=[(Ax,Ay),(hx-d,Ay),(hx,Ay-d),(3474.63-d,-1460.6+d),(3474.63,-1460.6)]
    print(' d=%d %s'%(d,S(pts,0.5)))
print('--- 命中既有斜线中段(3474.63,-1460.6)附近探点---')
# 既有续线斜是否被新线压中段即可连通; 选横段后斜触其一段
for (px,py) in [(3461.071,-1447.036),(3455.0,-1453.6),(3445.0,-1446.0),(3434.071,-1420.036)]:
    pts=[(Ax,Ay),(hx-6,Ay),(hx,Ay-6),(hx+6,Ay-6),(px,py)]
    print(' end(%.1f,%.1f) %s'%(px,py,S(pts,0.5)))
