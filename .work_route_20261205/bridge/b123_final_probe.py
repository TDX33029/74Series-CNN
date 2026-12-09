#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B12-3 终验：七焊盘坐标/新孔或直达 + 删九stub后ADDR线邻域。只读。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import fills as FIL, exact_clr as X
snap=json.load(open('.work_route_20261205/bridge/B12-3_HOSTIO_snap_now.json',encoding='utf-8'))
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
fills=FIL.load('.work_route_20261205/dumps_now/B12-3_HOSTIO.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def S(net,lay,a,b,c,d,W,model=None):
    return X.seg_bad(model or m,net,lay,a,b,c,d,W,extra=0.5)
def vc(net,x,y,model=None):
    bad=X.via_bad(model or m,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
want={'R9003','R9004','R9008','R9015','R9011','R9014','R9002','Q7'}
PADS=[]
for c in snap['components']:
    if c.get('designator') in want:
        for p in c.get('pads') or []:
            if (p.get('net') or '')=='GND':
                PADS.append((c.get('designator'),float(p['x']),float(p['y'])))
                print('PAD',c.get('designator'),'GND L%s'%(p.get('layer')),(round(float(p['x']),2),round(float(p['y']),2)))
gnds=[(float(v['x']),float(v['y'])) for v in snap['copper']['vias'] if (v.get('net') or '')=='GND']
for (nm,x,y) in PADS:
    print('--- %s (%.2f,%.2f) ---'%(nm,x,y))
    near=sorted(gnds,key=lambda t: math.hypot(t[0]-x,t[1]-y))[:3]
    for (vx,vy) in near:
        fl={L:inF('GND',L,vx,vy) for L in [1,15,17]}
        print('  via(%.1f,%.1f)d=%.1f fill=%s HV20=%s|%s VH20=%s|%s HV10=%s|%s'%(
            vx,vy,math.hypot(vx-x,vy-y),fl,
            S('GND',2,x,y,vx,y,20.0),S('GND',2,vx,y,vx,vy,20.0),
            S('GND',2,x,y,x,vy,20.0),S('GND',2,x,vy,vx,vy,20.0),
            S('GND',2,x,y,vx,y,10.0),S('GND',2,vx,y,vx,vy,10.0)))
    print('  exits:',[(tag,W) for tag in ['E','W','N','S'] for W in [20.0]
        if not S('GND',2,x,y,x+{'E':60,'W':-60,'N':0,'S':0}[tag],y+{'E':0,'W':0,'N':-60,'S':60}[tag],W)])
    # 新孔直下候选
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
            if not hv20 or not vh20:
                hits.append((math.hypot(dx,dy),vx,vy,fl,hv20,vh20))
    hits.sort()
    for (d,vx,vy,fl,hv20,vh20) in hits[:5]:
        print('  NH(%.1f,%.1f)d=%.1f fill=%s HV20=%s VH20=%s'%(vx,vy,d,fl,hv20,vh20))
# Clearance 对象
tr={str(l.get('primitiveId') or ''):l for l in snap['copper']['lines']}
vi={str(v.get('primitiveId') or ''):v for v in snap['copper']['vias']}
print('--- CLR objs ---')
for pid in ['c0b11a3b31cc5f1e','f09ae9eb1c502ce9','1f29936f5101bfc4','8d3dc9de0f80fdab']:
    print(pid[:16],tr.get(pid) or vi.get(pid))
