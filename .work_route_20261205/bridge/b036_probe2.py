#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-6 精探：六焊盘同层出路 + 两+VLED焊盘新孔 + \$3N471线邻域。只读。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import fills as FIL, exact_clr as X
snap=json.load(open('.work_route_20261205/bridge/B03-6_MEMORY_snap_now.json',encoding='utf-8'))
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
fills=FIL.load('.work_route_20261205/dumps_now/B03-6_MEMORY.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def S(net,lay,a,b,c,d,W,model=None):
    return X.seg_bad(model or m,net,lay,a,b,c,d,W,extra=0.5)
def vc(net,x,y,model=None):
    bad=X.via_bad(model or m,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
# 六焊盘
PADS=[('R4014_1','+VLED',3458.00,-2024.00),('R3018_1','+VLED',3458.00,-2216.00),
 ('Q3013_2','GND',3602.40,-2786.60),('Q3015_2','GND',3602.40,-2298.60),
 ('Q3014_2','GND',3602.40,-2420.60),('Q3009_2','GND',3602.40,-2542.60)]
# 找每焊盘同层出路 (W20/W10 八方向 60mil stub + 近孔直连)
def exits(net,x,y):
    res=[]
    for (dx,dy,tag) in [(60,0,'E'),(-60,0,'W'),(0,-60,'N'),(0,60,'S'),(42,-42,'NE'),(42,42,'SE'),(-42,-42,'NW'),(-42,42,'SW')]:
        for W in (20.0,10.0,6.0):
            if not S(net,2,x,y,x+dx,y+dy,W): res.append((tag,'W%.0f'%W)); break
    return res
for (nm,net,x,y) in PADS:
    print(nm,net,'(%.2f,%.2f)'%(x,y),'exits=',exits(net,x,y),'fillL18/L1=',inF(net,18,x,y),inF(net,1,x,y))
# 两+VLED焊盘新孔扫描 (L2层, 同层stub到孔)
for (nm,net,x,y) in PADS[:2]:
    print('--- newhole %s ---'%nm)
    hits=[]
    for dy in range(-80,81,4):
        for dx in range(-80,81,4):
            if dx==0 and dy==0: continue
            vx,vy=x+dx,y+dy
            if vc(net,vx,vy): continue
            fl=inF(net,18,vx,vy)
            if not fl: continue
            s20=S(net,2,x,y,vx,vy,20.0); s10=S(net,2,x,y,vx,vy,10.0)
            hv20=S(net,2,x,y,vx,y,20.0) or S(net,2,vx,y,vx,vy,20.0)
            hv10=S(net,2,x,y,vx,y,10.0) or S(net,2,vx,y,vx,vy,10.0)
            hits.append((math.hypot(dx,dy),vx,vy,fl,s20,s10,hv20,hv10))
    hits.sort()
    for (d,vx,vy,fl,s20,s10,hv20,hv10) in hits[:10]:
        print('  NH(%.1f,%.1f)d=%.1f fill=%s diag20=%s diag10=%s HV20=%s HV10=%s'%(vx,vy,d,fl,s20,s10,hv20,hv10))
# 四Q焊盘最近GND孔 (同层直连候选)
gnds=[(float(v['x']),float(v['y'])) for v in snap['copper']['vias'] if (v.get('net') or '')=='GND']
for (nm,net,x,y) in PADS[2:]:
    near=sorted(gnds,key=lambda t: math.hypot(t[0]-x,t[1]-y))[:3]
    print('--- %s near GND holes ---'%nm)
    for (vx,vy) in near:
        fl={L:inF(net,L,vx,vy) for L in [1,15,17]}
        print('  via(%.1f,%.1f)d=%.1f fill=%s HV20=%s|%s VH20=%s|%s diag20=%s'%(
            vx,vy,math.hypot(vx-x,vy-y),fl,
            S(net,2,x,y,vx,y,20.0),S(net,2,vx,y,vx,vy,20.0),
            S(net,2,x,y,x,vy,20.0),S(net,2,x,vy,vx,vy,20.0),
            S(net,2,x,y,vx,vy,20.0)))
# \$3N471 线邻域: 线端衔接 + 孔(3610,-2818.3)周边线
print('--- \$3N471 chain ---')
for l in snap['copper']['lines']:
    x1,y1,x2,y2=float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY'])
    if (l.get('net') or '')=='$3N471' and min(x1,x2)<3700 and max(x1,x2)>3400 and -2900<min(y1,y2)<-2750:
        print(' ',str(l.get('primitiveId') or '')[:16],'L%s'%l.get('layer'),(round(x1,1),round(y1,1)),'->',(round(x2,1),round(y2,1)),'W',l.get('lineWidth'))
