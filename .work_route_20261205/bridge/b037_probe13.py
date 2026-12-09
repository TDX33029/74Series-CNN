#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-7 探针13：删无头L18链后ADDR7主干 + R4029东柱南下/北上。只读。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import fills as FIL, exact_clr as X
snap=json.load(open('.work_route_20261205/bridge/B03-7_MEMORY_snap_now.json',encoding='utf-8'))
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
CHAIN=[(3420.0,-943.04,3420.0,-948.35),(3420.0,-948.35,3420.0,-978.4),(3420.0,-948.35,3430.0,-948.35),(3430.0,-948.35,3430.0,-958.4),(3430.0,-958.4,3440.0,-958.4)]
def ischain(t):
    return t[0]=='+VLED' and t[1]==18 and any(abs(t[2]-a)<0.6 and abs(t[3]-b)<0.6 and abs(t[4]-c)<0.6 and abs(t[5]-d)<0.6 for (a,b,c,d) in CHAIN)
# 模型: 删45ce孔 + 删链
m2=dict(m)
m2['vias']=[v for v in m['vias'] if not (v[0]=='+VLED' and abs(v[1]-3430.0)<0.01 and abs(v[2]+1065.0)<0.01)]
m2['holes']=[h for h in m['holes'] if not (h[0]=='+VLED' and abs(h[1]-3430.0)<0.01 and abs(h[2]+1065.0)<0.01)]
m2['tracks']=[t for t in m['tracks'] if not ischain(t)]
print('model del chain:',len(m['tracks'])-len(m2['tracks']))
def S(net,lay,a,b,c,d,W,model=None):
    return X.seg_bad(model or m2,net,lay,a,b,c,d,W,extra=0.5)
print('--- ADDR7 keep mainline (after chain del) ---')
print(' main:',S('POOL1_OUT_ADDR7',18,762.55,-932.83,3446.02,-932.83,10.0))
print('--- R4029 east column south ---')
x,y=3410.0,-943.0
for ex in (3422.0,3426.0,3430.0,3434.0,3438.0,3442.0):
    for W in (10.0,6.0):
        s1=S('+VLED',2,x,y,ex,y,W)
        s2=S('+VLED',2,ex,y,ex,-1068.3,W)
        s3=S('+VLED',2,ex,-1068.3,3440.0,-1068.3,W)
        print(' ex=%.0f W%.0f stub=%s V=%s H=%s'%(ex,W,s1,s2,s3))
print('--- R4029 east column north to L18 chain ---')
for ex in (3422.0,3430.0,3434.0):
    for W in (10.0,6.0):
        s1=S('+VLED',2,x,y,ex,y,W)
        s2=S('+VLED',2,ex,y,ex,-821.0,W)
        s3=S('+VLED',2,ex,-821.0,3410.0,-821.0,W)
        s4=S('+VLED',2,ex,-821.0,3370.0,-821.0,W)
        print(' ex=%.0f W%.0f stub=%s V=%s H3410=%s H3370=%s'%(ex,W,s1,s2,s3,s4))
print('--- \$2N1446 geometry ---')
for l in snap['copper']['lines']:
    if (l.get('net') or '') in ('$2N1446','$2N1437') :
        print(' ',str(l.get('primitiveId') or '')[:16],l.get('net'),'L%s'%l.get('layer'),(round(float(l['startX']),1),round(float(l['startY']),1)),'->',(round(float(l['endX']),1),round(float(l['endY']),1)),'W',l.get('lineWidth'))
