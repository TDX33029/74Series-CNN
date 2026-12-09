#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-3 探针4：三Q焊盘同层引出各探 + dec1旧线两端衔接微调。只读。"""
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
def S(net,lay,a,b,c,d,W,model=None,extra=0.5):
    return X.seg_bad(model or m,net,lay,a,b,c,d,W,extra=extra)
# 三Q焊盘到最近GND孔 (同层L2, W20/10/6)
targets=[('Q3009',3602.4,-770.63,3600.0,-738.3),('Q3004',3602.4,-1624.6,3600.0,-1638.3),('Q3005',3602.4,-1694.6,3600.0,-1698.3)]
for name,x1,y1,x2,y2 in targets:
    for W in (20.0,10.0,6.0):
        print(name,'W%.0f'%W,'Hstub=%s'%S('GND',2,x1,y1,x2,y1,W),'diag=%s'%S('GND',2,x2,y1,x2,y2,W))
# 串行入模: 加Q3009两段后重探Q3004/Q3005
m1=dict(m); m1['tracks']=list(m['tracks'])+[('GND',2,3602.4,-770.63,3600.0,-770.63,20.0),('GND',2,3600.0,-770.63,3600.0,-738.3,20.0),
    ('GND',2,3602.4,-1624.6,3600.0,-1624.6,20.0),('GND',2,3600.0,-1624.6,3600.0,-1638.3,20.0)]
# 注意 m1 含 Q3004 两段(尚待验证是否与$3N343新线撞) - 仅验Q3005自洽
print('Q3005 in m1 W20:',S('GND',2,3602.4,-1694.6,3600.0,-1694.6,20.0,m1), S('GND',2,3600.0,-1694.6,3600.0,-1698.3,20.0,m1))
# $3N343 绕线: 删旧线后三段南/北, 与三Q新线同模互撞检验
NET='$3N343'; Y=-1655.3858; XE=3680.5807; XW=3500.6511
m2=dict(m1); m2['tracks']=[t for t in m1['tracks'] if not (t[0]==NET and t[1]==2 and abs(t[2]-XE)<0.01 and abs(t[4]-XW)<0.01)]
print('--- 343绕线(与三Q新线同模) ---')
for off in (-12,-15,-18,-22,12,15,18,22):
    yy=Y+off; a=abs(off)
    segs=[(NET,2,XE,Y,XE-a,yy,10.0),(NET,2,XE-a,yy,XW+a,yy,10.0),(NET,2,XW+a,yy,XW,Y,10.0)]
    bads=[X.seg_bad(m2,net,lay,aa,b,cc,d,W,extra=0.5) for (net,lay,aa,b,cc,d,W) in segs]
    print(' off=%+d clean=%s bads=%s'%(off,all(not b for b in bads),bads))
    if all(not b for b in bads): print('  *** CAND',segs)
