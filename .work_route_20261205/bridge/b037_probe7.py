#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-7 探针7：R4029 W6出路+多段 + ADDR7东端45尾/长绕 + L18 stub链复核。只读。"""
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
fills=FIL.load('.work_route_20261205/dumps_now/B03-7_MEMORY.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def S(net,lay,a,b,c,d,W,model=None):
    return X.seg_bad(model or m,net,lay,a,b,c,d,W,extra=0.5)
def vc(net,x,y,model=None):
    bad=X.via_bad(model or m,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
x,y=3410.0,-943.0
print('--- R4029 W6 exits 40mil ---')
for (dx,dy,tag) in [(40,0,'E'),(-40,0,'W'),(0,-40,'N'),(0,40,'S'),(28,-28,'NE'),(28,28,'SE'),(-28,-28,'NW'),(-28,28,'SW')]:
    b=S('+VLED',2,x,y,x+dx,y+dy,6.0)
    print(' ',tag,'CLEAN' if not b else b)
print('--- R4029 multi-seg exhaustive (W6/W10) ---')
# 枚举: stub方向 d1 到中点 p1, 再HV到孔; 孔全扫
def cleansegs(segs,W):
    return all(not S('+VLED',2,a,b,c,d,W) for (a,b,c,d) in segs)
found=[]
dirs=[(40,0),(-40,0),(0,-40),(0,40),(28,-28),(28,28),(-28,-28),(-28,28)]
for (dx,dy) in dirs:
    p1=(x+dx,y+dy)
    for W in (6.0,10.0):
        if S('+VLED',2,x,y,p1[0],p1[1],W): continue
        for hy in range(-1080,-800,4):
            for hx in range(3320,3501,4):
                vx,vy=float(hx),float(hy)
                if vc('+VLED',vx,vy): continue
                if not inF('+VLED',18,vx,vy): continue
                # HV, VH, diag(若45)
                cands=[[(p1[0],p1[1],vx,p1[1]),(vx,p1[1],vx,vy)],
                       [(p1[0],p1[1],p1[0],vy),(p1[0],vy,vx,vy)]]
                if abs(abs(vx-p1[0])-abs(vy-p1[1]))<0.6: cands.append([(p1[0],p1[1],vx,vy)])
                for cc in cands:
                    if all(not S('+VLED',2,a,b,c,d,W) for (a,b,c,d) in cc):
                        found.append((math.hypot(vx-x,vy-y),W,p1,vx,vy,cc))
                        break
                if found and found[-1][3]==vx and found[-1][4]==vy: break
found.sort()
for f in found[:12]: print('  ',f)
if not found: print('  (none)')
print('--- ADDR7 east tail variants (L18, 删stub+旧线) ---')
mm=dict(m); mm['tracks']=[t for t in m['tracks'] if not (t[0]=='POOL1_OUT_ADDR7' and t[1]==18 and abs(t[2]-762.5481)<0.01)]
mm['tracks']=[t for t in mm['tracks'] if not (t[0]=='+VLED' and t[1]==18 and abs(t[2]-3410.0)<0.01)]
# 东端: 主干y=-932.83到x=3350, 再45到(3446.02,-1028.85)? 或南下到y=-1010再东到3446再北
for (tag,segs) in [
 ('S78-45',[(762.55,-932.83,3350.00,-932.83),(3350.00,-932.83,3446.02,-1028.85),(3446.02,-1028.85,3446.02,-932.83)]),
 ('S100-H-V',[(762.55,-932.83,3350.00,-932.83),(3350.00,-932.83,3350.00,-1032.83),(3350.00,-1032.83,3446.02,-1032.83),(3446.02,-1032.83,3446.02,-932.83)]),
 ('S60-45',[(762.55,-932.83,3386.02,-932.83),(3386.02,-932.83,3446.02,-992.83),(3446.02,-992.83,3446.02,-932.83)]),
]:
    print(tag,[S('POOL1_OUT_ADDR7',18,a,b,c,d,10.0,mm) for (a,b,c,d) in segs])
