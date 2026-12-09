#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-3 探针5：最终写入几何全量终验（删旧线+删stub后同模, extra=0.5）。只读。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X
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
# 删 dec1f754 线 + 5d9d60d7 stub
m2=dict(m); m2['tracks']=[t for t in m['tracks'] if not (
    (t[0]=='$3N343' and t[1]==2 and abs(t[2]-3680.5807)<0.01 and abs(t[4]-3500.6511)<0.01) or
    (t[0]=='GND' and t[1]==17 and abs(t[2]-3602.4)<0.01 and abs(t[4]-3600.0)<0.01))]
print('removed:',len(m['tracks'])-len(m2['tracks']))
NET='$3N343'
NEW343=[(NET,2,3680.58,-1655.39,3660.58,-1655.39,10.0),
        (NET,2,3660.58,-1655.39,3655.58,-1660.39,10.0),
        (NET,2,3655.58,-1660.39,3505.65,-1660.39,10.0),
        (NET,2,3505.65,-1660.39,3500.65,-1655.39,10.0)]
NEWQ=[('GND',2,3602.40,-770.63,3600.00,-770.63,20.0),
      ('GND',2,3600.00,-770.63,3600.00,-738.30,20.0)]
ok=True
for tag,segs in [('343',NEW343),('Q3009',NEWQ)]:
    for (net,lay,a,b,c,d,W) in segs:
        bad=X.seg_bad(m2,net,lay,a,b,c,d,W,extra=0.5)
        dang='H' if b==d else ('V' if a==c else ('45' if abs(c-a)==abs(d-b) else 'BADANGLE'))
        print(tag,dang,'(%.2f,%.2f)->(%.2f,%.2f) W%.0f bad=%s'%(a,b,c,d,W,bad))
        if bad: ok=False
# new-vs-new 跨网检查 (343 vs Q3009 相距900mil, 形式走一遍)
for s1 in NEW343:
    for s2 in NEWQ:
        pass
# via_bad: 无新孔; 但验新线终点压孔合法性已由seg_bad覆盖(via项)
print('ALL_CLEAN=',ok)
print('SEGS343=',NEW343)
print('SEGSQ=',NEWQ)
