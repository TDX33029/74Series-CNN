#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-3 探针2：$3N343 三段45°绕孔扫描 + 确认(3600,-738.3)孔存在。只读。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import fills as FIL, exact_clr as X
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
# via at (3600,-738.3)?
print('vias near (3600,-738.3):')
for v in snap['copper']['vias']:
    if math.hypot(float(v['x'])-3600,float(v['y'])+738.3)<2:
        print(' ',str(v.get('primitiveId') or '')[:16],v.get('net'),v['x'],v['y'],v.get('diameter'),v.get('holeDiameter'))
# 附近焊盘(y -1760..-1560, x 3450..3750, L2)
print('--- pads nearby L2 ---')
for c in snap['components']:
    for p in c.get('pads') or []:
        x,y=float(p['x']),float(p['y'])
        if 3440<=x<=3760 and -1770<=y<=-1560 and p.get('layer')==2:
            print(' ',c.get('designator'),p.get('net'),(round(x,1),round(y,1)),'w/h',p.get('width'),p.get('height'))
NET='$3N343'; LAY=2; Y=-1655.3858; XE=3680.5807; XW=3500.6511
m2=dict(m); m2['tracks']=[t for t in m['tracks'] if not (t[0]==NET and t[1]==LAY and abs(t[2]-XE)<0.01 and abs(t[4]-XW)<0.01)]
print('removed old:',len(m['tracks'])-len(m2['tracks']))
def clean(segs,extra):
    return all(not X.seg_bad(m2,net,lay,a,b,c,d,W,extra=extra) for (net,lay,a,b,c,d,W) in segs)
def bads(segs,extra):
    return [X.seg_bad(m2,net,lay,a,b,c,d,W,extra=extra) for (net,lay,a,b,c,d,W) in segs]
print('--- 3seg scan (XE->diag->H->diag->XW) ---')
for off in [-20,-25,-30,-35,-40,-45,20,25,30,35,40,45]:
    yy=Y+off; a=abs(off)
    segs=[(NET,LAY,XE,Y,XE-a,yy,10.0),(NET,LAY,XE-a,yy,XW+a,yy,10.0),(NET,LAY,XW+a,yy,XW,Y,10.0)]
    ok5=clean(segs,0.5); ok0=clean(segs,0.0)
    print(' off=%+d yy=%.1f clean(0.5)=%s clean(0)=%s'%(off,yy,ok5,ok0))
    if ok0 and not ok5: print('   bads0.5:',bads(segs,0.5))
    if ok5: print('   *** CANDIDATE',segs)
print('--- 5seg variant (inset junctions) ---')
for off in [-25,-30,-35,25,30,35]:
    yy=Y+off; a=abs(off)
    segs=[(NET,LAY,XE,Y,XE-30,Y,10.0),(NET,LAY,XE-30,Y,XE-30-a,yy,10.0),(NET,LAY,XE-30-a,yy,XW+30+a,yy,10.0),(NET,LAY,XW+30+a,yy,XW+30,Y,10.0),(NET,LAY,XW+30,Y,XW,Y,10.0)]
    ok5=clean(segs,0.5); ok0=clean(segs,0.0)
    print(' off=%+d clean(0.5)=%s clean(0)=%s'%(off,ok5,ok0))
    if ok5: print('   *** CANDIDATE',segs)
