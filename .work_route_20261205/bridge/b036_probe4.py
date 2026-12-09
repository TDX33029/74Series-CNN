#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-6 r27后定性：Q3014/Q3009焊盘+L17新线断口 + 替代路线探针。只读。"""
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
tr={str(l.get('primitiveId') or ''):l for l in snap['copper']['lines']}
vi={str(v.get('primitiveId') or ''):v for v in snap['copper']['vias']}
def show(pid):
    l=tr.get(pid) or vi.get(pid)
    print(pid[:16],l)
print('--- r27残余对象 ---')
for pid in ['a6c819fac3af3191','7c91229ecaffa808']:
    show(pid)
print('--- 旧stub (88d109b7/9e952faa) 与新线共存? ---')
for pid in ['88d109b701d68f3c','9e952faa91191210']:
    show(pid)
print('--- L2 新线 (C3/C4) ---')
for l in snap['copper']['lines']:
    if (l.get('net') or '')=='GND' and l.get('layer')==2 and float(l['startX'])>3580:
        print(str(l.get('primitiveId') or '')[:16],(round(float(l['startX']),2),round(float(l['startY']),2)),'->',(round(float(l['endX']),2),round(float(l['endY']),2)),'W',l.get('lineWidth'))
print('--- Q3014/Q3009 焊盘邻域 GND线 (L2/L17) ---')
for (nm,px,py) in [('Q3014',3602.40,-2420.60),('Q3009',3602.40,-2542.60)]:
    print(' %s:'%nm)
    for l in snap['copper']['lines']:
        if (l.get('net') or '')!='GND': continue
        x1,y1,x2,y2=float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY'])
        if math.hypot(x1-px,y1-py)<130 or math.hypot(x2-px,y2-py)<130:
            print('  ',str(l.get('primitiveId') or '')[:16],'L%s'%l.get('layer'),(round(x1,1),round(y1,1)),'->',(round(x2,1),round(y2,1)),'W',l.get('lineWidth'))
def S(net,lay,a,b,c,d,W,model=None):
    return X.seg_bad(model or m,net,lay,a,b,c,d,W,extra=0.5)
print('--- 替代路线探针 ---')
# Q3014: 焊盘L2 (3602.4,-2420.6) -> 孔(3600,-2328.3): HV已证在写入前干净(已写), 但原生未认。
# 换孔: (3600,-2188.3)/(3590,-2658.3) HV/VH W20/W10
for (nm,x,y) in [('Q3014',3602.40,-2420.60),('Q3009',3602.40,-2542.60)]:
    gnds=[(float(v['x']),float(v['y'])) for v in snap['copper']['vias'] if (v.get('net') or '')=='GND']
    near=sorted(gnds,key=lambda t: math.hypot(t[0]-x,t[1]-y))[:4]
    print(' %s nearest:'%nm)
    for (vx,vy) in near:
        print('  via(%.1f,%.1f)d=%.1f HV20=%s|%s VH20=%s|%s HV10=%s|%s'%(
            vx,vy,math.hypot(vx-x,vy-y),
            S('GND',2,x,y,vx,y,20.0),S('GND',2,vx,y,vx,vy,20.0),
            S('GND',2,x,y,x,vy,20.0),S('GND',2,x,vy,vx,vy,20.0),
            S('GND',2,x,y,vx,y,10.0),S('GND',2,vx,y,vx,vy,10.0)))
# 新孔候选: 焊盘同层直达 (W20 HV)
def vc(net,x,y):
    bad=X.via_bad(m,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
fills=FIL.load('.work_route_20261205/dumps_now/B03-6_MEMORY.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
for (nm,x,y) in [('Q3014',3602.40,-2420.60),('Q3009',3602.40,-2542.60)]:
    print(' %s newhole:'%nm)
    hits=[]
    for dy in range(-60,61,4):
        for dx in range(-60,61,4):
            if dx==0 and dy==0: continue
            vx,vy=x+dx,y+dy
            if vc('GND',vx,vy): continue
            fl={L:inF('GND',L,vx,vy) for L in [1,15,17]}
            if not any(fl.values()): continue
            hv20=S('GND',2,x,y,vx,y,20.0) or S('GND',2,vx,y,vx,vy,20.0)
            hv10=S('GND',2,x,y,vx,y,10.0) or S('GND',2,vx,y,vx,vy,10.0)
            vh20=S('GND',2,x,y,x,vy,20.0) or S('GND',2,x,vy,vx,vy,20.0)
            diag20=S('GND',2,x,y,vx,vy,20.0) if abs(abs(vx-x)-abs(vy-y))<0.6 else None
            hits.append((math.hypot(dx,dy),vx,vy,fl,hv20,hv10,vh20,diag20))
    hits.sort()
    for (d,vx,vy,fl,hv20,hv10,vh20,diag20) in hits[:8]:
        print('  NH(%.1f,%.1f)d=%.1f fill=%s HV20=%s HV10=%s VH20=%s diag20=%s'%(vx,vy,d,fl,hv20,hv10,vh20,diag20))
