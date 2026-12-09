#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-7 r29A后：R4029焊盘+L18链断口 + ADDR7 L2换层探针。只读。"""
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
tr={str(l.get('primitiveId') or ''):l for l in snap['copper']['lines']}
vi={str(v.get('primitiveId') or ''):v for v in snap['copper']['vias']}
def show(pid):
    print(pid[:16],tr.get(pid) or vi.get(pid))
print('--- objects ---')
for pid in ['45ce1a1859371d9a','14e01b9d976bca66','1c5d2350abd14689','ec949b00d610f311']:
    show(pid)
print('--- +VLED L18 lines near R4029 (3410,-943) ---')
for l in snap['copper']['lines']:
    if (l.get('net') or '')!='+VLED' or l.get('layer')!=18: continue
    x1,y1,x2,y2=float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY'])
    if math.hypot((x1+x2)/2-3420,(y1+y2)/2+950)<160:
        print(' ',str(l.get('primitiveId') or '')[:16],(round(x1,1),round(y1,1)),'->',(round(x2,1),round(y2,1)))
print('--- R4029 pad exits (post-r29A model) ---')
def S(net,lay,a,b,c,d,W):
    return X.seg_bad(m,net,lay,a,b,c,d,W,extra=0.5)
x,y=3410.0,-943.0
for (dx,dy,tag) in [(40,0,'E'),(-40,0,'W'),(0,-40,'N'),(0,40,'S'),(28,-28,'NE'),(28,28,'SE'),(-28,-28,'NW'),(-28,28,'SW')]:
    for W in (10.0,6.0):
        b=S('+VLED',2,x,y,x+dx,y+dy,W)
        if not b: print(' ',tag,'W%.0f CLEAN'%W)
print('--- ADDR7 L2 detour (删L18旧线后) ---')
mm=dict(m); mm['tracks']=[t for t in m['tracks'] if not (t[0]=='POOL1_OUT_ADDR7' and t[1]==18 and abs(t[2]-762.5481)<0.01)]
# L2东端衔接: 971b (3446.0,-932.8)->(3469.9,-909.0) 与 a842 (3469.9,-909)->(3475,-909)
print('L2 seg check:',[S('POOL1_OUT_ADDR7',2,3446.02,-932.83,3446.02,-932.83,10.0)])
for (tag,segs) in [
 ('L2 N30',[(762.55,-932.83,762.55,-902.83),(762.55,-902.83,3446.02,-902.83),(3446.02,-902.83,3446.02,-932.83)]),
 ('L2 S30',[(762.55,-932.83,762.55,-962.83),(762.55,-962.83,3446.02,-962.83),(3446.02,-962.83,3446.02,-932.83)]),
 ('L2 S60',[(762.55,-932.83,762.55,-992.83),(762.55,-992.83,3446.02,-992.83),(3446.02,-992.83,3446.02,-932.83)]),
 ('L2 N60',[(762.55,-932.83,762.55,-872.83),(762.55,-872.83,3446.02,-872.83),(3446.02,-872.83,3446.02,-932.83)]),
]:
    print(tag,[S('POOL1_OUT_ADDR7',2,a,b,c,d,10.0) for (a,b,c,d) in segs])
