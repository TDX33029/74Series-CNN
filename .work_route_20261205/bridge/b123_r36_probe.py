#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B12-3 r36探针：ADDR13局部南偏小绕(删现3段北偏新线后模型),只读。"""
import json, os, sys, math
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
# 当前盘面上的ADDR13三段(r35新建)坐标识别,建删后模型
NEWADDR=[(2493.474,-1447.036,2520.474,-1420.036),(2520.474,-1420.036,3434.071,-1420.036),(3434.071,-1420.036,3461.071,-1447.036)]
def isnew(l):
    try:
        a=(float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY']))
    except Exception: return False
    return (l.get('net') or '')=='ADDR13' and l.get('layer')==18 and any(abs(a[0]-n[0])<0.6 and abs(a[1]-n[1])<0.6 and abs(a[2]-n[2])<0.6 and abs(a[3]-n[3])<0.6 for n in NEWADDR)
hits=[str(l.get('primitiveId') or '') for l in snap['copper']['lines'] if isnew(l)]
print('new ADDR13 segs found:',len(hits),[h[:12] for h in hits])
keep=[]
for ln,(n,lay,x1,y1,x2,y2,w) in zip(snap['copper']['lines'], base['tracks']):
    if isnew(ln): continue
    keep.append((n,lay,x1,y1,x2,y2,float(ln.get('lineWidth') or ln.get('width') or 6)))
m={'tracks':keep,'pads':base['pads'],'vias':list(base['vias']),'holes':list(base['holes']),'box':base['box']}
def S(net,lay,a,b,c,d,W,extra=0.5,model=None):
    return X.seg_bad(model or m,net,lay,a,b,c,d,W,extra=extra)
Ax,Ay=2493.474,-1447.036; Bx,By=3461.071,-1447.036
hx,hy=3420.0,-1428.3
def path_bad(pts,W=10.0,extra=0.5):
    return [S('ADDR13',18,pts[i][0],pts[i][1],pts[i+1][0],pts[i+1][1],W,extra) for i in range(len(pts)-1)]
print('orig straight (delmodel):',path_bad([(Ax,Ay),(Bx,By)]))
# variants: local jog centered near hx, various halfwidths w (diag run) and depth d
for (pre_c,post_c,d) in [(3408,3432,12),(3406,3434,14),(3410,3430,10),(3404,3436,16),
                          (3396,3444,24),(3400,3440,20),(3390,3450,30),(3380,3460,40)]:
    # H to (pre_c,Ay) -> 45 to (hx, Ay-d) [requires pre_c = hx-d] -> H to (post_c, Ay-d) -> 45 to (post_c+d, Ay) -> H to B
    pts=[(Ax,Ay),(pre_c,Ay),(hx,Ay-d),(post_c,Ay-d),(post_c+d,Ay),(Bx,By)]
    if pre_c!=hx-d or post_c!=hx+d:
        print(' skip asym',pre_c,post_c,d); continue
    print('JOG w=%d d=%d extra0.5=%s extra0=%s'%(pre_c,d,path_bad(pts),path_bad(pts,extra=0.0)))
# simpler symmetric: choose d, points (hx-d,Ay)->(hx,Ay-d)->(hx+d,Ay-d)->(hx+2d,Ay)
for d in (4,5,6,8,10,12,15,20,25,30):
    pts=[(Ax,Ay),(hx-d,Ay),(hx,Ay-d),(hx+d,Ay-d),(hx+2*d,Ay),(Bx,By)]
    print('SYM d=%d %s'%(d,path_bad(pts)))
# ADDR10 structures near south corridor?
print('--- vias/tracks L18 near x3300-3500,y-1500..-1380 ---')
for v in snap['copper']['vias']:
    x,y=float(v['x']),float(v['y'])
    if 3300<x<3520 and -1520<y<-1380: print(' via',v.get('net'),(x,y),str(v.get('primitiveId') or '')[:12])
for l in snap['copper']['lines']:
    if l.get('layer')==18:
        x1,y1,x2,y2=float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY'])
        if max(x1,x2)>3300 and min(x1,x2)<3520 and max(y1,y2)>-1520 and min(y1,y2)<-1380:
            print(' line',l.get('net'),(round(x1,1),round(y1,1)),'->',(round(x2,1),round(y2,1)),str(l.get('primitiveId') or '')[:12])
