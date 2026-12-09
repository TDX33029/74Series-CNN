#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-7 探针6：R4029多段折线+新孔全扫 + ADDR7 L18 y全扫 + 同层stub判定。只读。"""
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
print('--- R4029 exits W10 ---')
for (dx,dy,tag) in [(60,0,'E'),(-60,0,'W'),(0,-60,'N'),(0,60,'S'),(42,-42,'NE'),(42,42,'SE'),(-42,-42,'NW'),(-42,42,'SW')]:
    b=S('+VLED',2,x,y,x+dx,y+dy,10.0)
    print(' ',tag,b if b else 'CLEAN')
print('--- R4029 newhole multi-seg scan ---')
# stub->(sx,y)->(sx,ty)->(hx,ty)->(hx,hy): 枚举 sx,ty,hx,hy 限近域
def segsclean(segs,W=10.0):
    return all(not S('+VLED',2,a,b,c,d,W) for (a,b,c,d) in segs)
found=[]
for sx in (3402.0,3406.0,3414.0,3418.0,3422.0):
    for ty in range(-1000,-880,8):
        if ty==y: continue
        for hx in range(3360,3461,8):
            for hy in (ty,):
                vx,vy=float(hx),float(hy)
                if vc('+VLED',vx,vy): continue
                if not inF('+VLED',18,vx,vy): continue
                segs=[(x,y,sx,y),(sx,y,sx,float(ty)),(sx,float(ty),vx,float(ty)),(vx,float(ty),vx,vy)]
                if segsclean(segs):
                    found.append((math.hypot(vx-x,vy-y),sx,float(ty),vx,vy))
found.sort()
for f in found[:10]: print('  ',f)
if not found: print('  (none)')
print('--- ADDR7 L18 y full scan ---')
mm=dict(m); mm['tracks']=[t for t in m['tracks'] if not (t[0]=='POOL1_OUT_ADDR7' and t[1]==18 and abs(t[2]-762.5481)<0.01)]
# 删stub后测(避免+VLED stub假撞)
mm['tracks']=[t for t in mm['tracks'] if not (t[0]=='+VLED' and t[1]==18 and abs(t[2]-3410.0)<0.01)]
for yy in range(-1020,-840,10):
    # 三段: 下探(762.55,-932.83)->(762.55,yy)->(3446.02,yy)->(3446.02,-932.83); 用H/V/45吗? V+H+V 正交
    segs=[(762.55,-932.83,762.55,float(yy)),(762.55,float(yy),3446.02,float(yy)),(3446.02,float(yy),3446.02,-932.83)]
    bads=[S('POOL1_OUT_ADDR7',18,a,b,c,d,10.0,mm) for (a,b,c,d) in segs]
    print(' y=%d clean=%s bads=%s'%(yy,all(not b for b in bads),bads))
