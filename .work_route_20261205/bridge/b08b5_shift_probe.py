#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B08b5 SHIFT_EN单网对种子盘面终验：新计划5段(含rip邻居改动9网)逐网对现棋盘铜验证。
关键: 板上现状铜=种子计划已写入部分。SHIFT_EN新线若压到现板铜(除被rip的9网外)即不可写。
本探针以当前snap为模型, 逐段查新SHIFT_EN线对全盘铜/焊盘/孔间距。只读。"""
import json, os, sys
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X
snap=json.load(open('.work_route_20261205/bridge/B08A_FC1_b5_snap_now.json',encoding='utf-8'))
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
plan=json.load(open('.work_route_20261205/bridge/b08b5_repair_out/plan_repair.json',encoding='utf-8'))
pm={v['net']:v for v in plan}
en='/B08_S09_FC1/FC_SHIFT_EN'
v=pm[en]
LAP=[1,2,15,16,17,18]
print('SHIFT_EN segments:')
for l in v.get('lines') or []:
    lay=LAP[l['Layer']]
    bad=X.seg_bad(m,en,lay,float(l['X1']),float(l['Y1']),float(l['X2']),float(l['Y2']),float(v.get('width') or 6),extra=0.0)
    print(' L%d (%.0f,%.0f)->(%.0f,%.0f) bad=%s'%(lay,l['X1'],l['Y1'],l['X2'],l['Y2'],bad))
print('vias:',v.get('vias'))
for (vx,vy) in v.get('vias') or []:
    bad=X.via_bad(m,en,float(vx),float(vy),r=7.875,extra=0.0)
    bad=[t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
    print(' via(%.1f,%.1f) bad=%s'%(vx,vy,bad))
