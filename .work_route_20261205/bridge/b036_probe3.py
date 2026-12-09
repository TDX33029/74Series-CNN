#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-6 探针3：同层引出中点->孔心 三种走向 + $3N471 新线端点吸附方案。只读。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X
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
def S(net,lay,a,b,c,d,W,model=None):
    return X.seg_bad(model or m,net,lay,a,b,c,d,W,extra=0.5)
# C1 R4014: 焊盘(3458,-2024) -> 孔(3474,-2060). 候选:
#  (a) 北上H/V: (3458,-2024)->(3458,-2060)->(3474,-2060)
#  (b) N45斜45: (3458,-2024)->(3474,-2040)->(3474,-2060)
#  (c) E直:H stub(3458,-2024)->(3474,-2024) 已知pad 1.85->试W6??
for (tag,segs) in [
 ('C1a 北V+H W10',[(3458.0,-2024.0,3458.0,-2060.0),(3458.0,-2060.0,3474.0,-2060.0)]),
 ('C1b 斜45+V W10',[(3458.0,-2024.0,3474.0,-2040.0),(3474.0,-2040.0,3474.0,-2060.0)]),
 ('C1c HV W6',[(3458.0,-2024.0,3474.0,-2024.0),(3474.0,-2024.0,3474.0,-2060.0)]),
 ('C2a 北V+H W10',[(3458.0,-2216.0,3458.0,-2252.0),(3458.0,-2252.0,3474.0,-2252.0)]),
 ('C2b 斜45+V W10',[(3458.0,-2216.0,3474.0,-2232.0),(3474.0,-2232.0,3474.0,-2252.0)]),
]:
    net='+VLED'
    W=10.0 if 'W10' in tag else 6.0
    print(tag,[S(net,2,a,b,c,d,W) for (a,b,c,d) in segs])
# 471方案: 远离孔(3610,-2818.3)且端点吸附
mm=dict(m); mm['tracks']=[t for t in m['tracks'] if not (t[0]=='$3N471' and t[1]==2 and abs(t[2]-3628.3208)<0.01)]
print('--- 471 candidate far routes ---')
for (tag,segs) in [
 ('E沿y=-2826至3650->斜至3628?,南绕',[(3628.32,-2826.00,3652.0,-2826.00),(3652.0,-2826.00,3676.0,-2850.00),(3676.0,-2850.00,3600.0,-2865.37)]),
 ('直斜微调(3628,-2826)->(3590,-2864)',[(3628.32,-2826.00,3590.00,-2864.00),(3590.00,-2864.00,3588.95,-2865.37)]),
 ('北绕y=-2800(H)->斜',[(3628.32,-2826.00,3628.32,-2800.00),(3628.32,-2800.00,3600.00,-2828.00),(3600.00,-2828.00,3588.95,-2865.37)]),
]:
    print(tag,[S('$3N471',2,a,b,c,d,10.0,mm) for (a,b,c,d) in segs])
# 查 3628.32,-2826.00 衔接线(96d4c887)是否吸附: 新线终点精确共点即可; 若新线不从该点出发改从3628.32附近连通?
# 471链: 96d4c887 (3772.5,-2826)->(3628.32,-2826) ; 466519f1 (3589,-2865.4)->(3565,-2865.4)
print('--- chain ends ---')
for l in snap['copper']['lines']:
    if str(l.get('primitiveId') or '').startswith(('96d4c887','466519f1')):
        print(str(l.get('primitiveId') or '')[:16],(l['startX'],l['startY']),'->',(l['endX'],l['endY']))
