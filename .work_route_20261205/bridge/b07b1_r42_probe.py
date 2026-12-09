#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B07b1 r42探针（离线）：三孔改跨层入条目 —— 孔心上/下层同网线压孔可行性。
原理: 孤立孔图形断口根源是L18填充内仅短线触孔, 原生不认。改在异层(L2/L16)画线
压孔顶面(孔环连通)使孔与主网图形连。逐孔扫异层压孔线。只读。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X
snap=json.load(open('.work_route_20261205/bridge/B07A_POOL2_b1_snap_now.json',encoding='utf-8'))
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
def S(net,lay,a,b,c,d,W,extra=0.5):
    return X.seg_bad(m,net,lay,a,b,c,d,W,extra=extra)
HOLES=[('1b290740',(848.67,571.0)),('2d75c579',(872.0,316.0)),('151abf20',(800.0,740.0))]
# 既有同网线端点/中段: 在每层找+VLED线终点吸附点
for pref,(hx,hy) in HOLES:
    print('=== %s (%.2f,%.2f) ==='%(pref,hx,hy))
    for L in (2,16,1,15,17):
        cands=[]
        for t in snap['copper']['lines']:
            if (t.get('net') or '')!='+VLED' or t.get('layer')!=L: continue
            for (ex,ey) in [(float(t['startX']),float(t['startY'])),(float(t['endX']),float(t['endY']))]:
                cands.append((math.hypot(ex-hx,ey-hy),ex,ey))
        cands.sort()
        for (dd,ex,ey) in cands[:2]:
            hv=S('+VLED',L,hx,hy,ex,hy,20.0) or S('+VLED',L,ex,hy,ex,ey,20.0)
            vh=S('+VLED',L,hx,hy,hx,ey,20.0) or S('+VLED',L,hx,ey,ex,ey,20.0)
            print('  L%d ->(%.1f,%.1f) d=%.0f HV20=%s VH20=%s'%(L,ex,ey,dd,hv,vh))
