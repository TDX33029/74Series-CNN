#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-8 终验：12 Q焊盘+2 R焊盘坐标/出路 + stub删除清单。只读。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import fills as FIL, exact_clr as X
snap=json.load(open('.work_route_20261205/bridge/B04R_CONV1-8_snap_now.json',encoding='utf-8'))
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
fills=FIL.load('.work_route_20261205/dumps_now/B04R_CONV1-8.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def S(net,lay,a,b,c,d,W,model=None):
    return X.seg_bad(model or m,net,lay,a,b,c,d,W,extra=0.5)
def vc(net,x,y,model=None):
    bad=X.via_bad(model or m,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
# 找全部目标焊盘精确坐标
want={'Q103','Q110','Q106','Q99','Q108','Q105','Q113','Q90','Q101','Q107','R202','R175'}
PADS=[]
for c in snap['components']:
    if c.get('designator') in want:
        for p in c.get('pads') or []:
            if (p.get('net') or '') in ('GND','+VLED'):
                PADS.append((c.get('designator'),p.get('net'),float(p['x']),float(p['y']),p.get('layer')))
                print('PAD',c.get('designator'),p.get('net'),'L%s'%(p.get('layer')),(round(float(p['x']),2),round(float(p['y']),2)))
print('--- per pad straight newhole (N/S/E/W 16/20/24) ---')
for (nm,net,x,y,lay) in PADS:
    print('--- %s %s (%.2f,%.2f) ---'%(nm,net,x,y))
    for (dx,dy,tag) in [(0,-20,'S'),(0,20,'N'),(0,-16,'S16'),(0,16,'N16'),(20,0,'E'),(-20,0,'W')]:
        vx,vy=x+dx,y+dy
        b=vc(net,vx,vy)
        s20=S(net,2,x,y,vx,vy,20.0); s10=S(net,2,x,y,vx,vy,10.0)
        fl={L:inF(net,L,vx,vy) for L in ([18] if net=='+VLED' else [1,15,17])}
        print('  NH%s(%.1f,%.1f) fill=%s vc=%s seg20=%s seg10=%s'%(tag,vx,vy,fl,b,s20,s10))
