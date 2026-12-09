#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-6 写入前终验：逐簇串行入模(extra=0.5)。新孔贴旁需走H/V: 焊盘(3458,y)->(holex,y)->(holex,holey)。
stub复用验证: L17/L1 stub延长压孔心(W20)。只读。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import fills as FIL, exact_clr as X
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
fills=FIL.load('.work_route_20261205/dumps_now/B03-6_MEMORY.json')
def inF(net,lay,x,y):
    return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
def vc(mm,net,x,y):
    bad=X.via_bad(mm,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
def S(mm,net,lay,a,b,c,d,W):
    return X.seg_bad(mm,net,lay,a,b,c,d,W,extra=0.5)

# 簇定义: (label, net, segs[(lay,x1,y1,x2,y2,W)], newholes[(x,y)], del_tracks_pred)
OLD471=(3628.3208,-2826.0028,3588.9509,-2865.3727)
def isold(t): return t[0]=='$3N471' and t[1]==2 and abs(t[2]-OLD471[0])<0.01 and abs(t[3]-OLD471[1])<0.01

CL=[
 ('C1_R4014','+VLED',[(2,3458.00,-2024.00,3474.00,-2024.00,10.0),(2,3474.00,-2024.00,3474.00,-2060.00,10.0)],[(3474.0,-2060.0)],None),
 ('C2_R3018','+VLED',[(2,3458.00,-2216.00,3474.00,-2216.00,10.0),(2,3474.00,-2216.00,3474.00,-2252.00,10.0)],[(3474.0,-2252.0)],None),
 ('C3_Q3013','GND',[(2,3602.40,-2786.60,3610.00,-2786.60,20.0),(2,3610.00,-2786.60,3610.00,-2818.30,20.0)],[],isold),
 ('C4_Q3015','GND',[(2,3602.40,-2298.60,3600.00,-2298.60,10.0),(2,3600.00,-2298.60,3600.00,-2328.30,10.0),],[],None),
 ('C5stub1','GND',[(17,3602.40,-2786.63,3610.00,-2786.63,20.0),(17,3610.00,-2786.63,3610.00,-2818.30,20.0)],[],isold),
 ('C6stub2','GND',[(17,3602.40,-2420.63,3600.00,-2420.63,20.0),(17,3600.00,-2420.63,3600.00,-2328.30,20.0)],[],None),
 ('C7stub3','GND',[(17,3602.40,-2542.63,3590.00,-2542.63,20.0),(17,3590.00,-2542.63,3590.00,-2658.30,20.0)],[],None),
]
# C4 用 W20? 前探 HV20 干净但与C3/C6竖线共孔不同线... C4与C6同到(3600,-2328.3): C4在L2,C6在L17,不同层不撞。
CL[3]=('C4_Q3015','GND',[(2,3602.40,-2298.60,3600.00,-2298.60,20.0),(2,3600.00,-2298.60,3600.00,-2328.30,20.0)],[],None)
allok=True
for (label,net,segs,newholes,delp) in CL:
    mm=dict(m)
    if delp is isold:
        mm['tracks']=[t for t in m['tracks'] if not isold(t)]
        print(' (del old471: %d removed)'%(len(m['tracks'])-len(mm['tracks'])))
    bads=[]
    for (lay,x1,y1,x2,y2,W) in segs:
        b=S(mm,net,lay,x1,y1,x2,y2,W)
        if b: bads.append(((lay,x1,y1,x2,y2,W),b))
    for (hx,hy) in newholes:
        b=vc(mm,net,hx,hy)
        if b: bads.append((('HOLE',hx,hy),b))
        print('  %s hole(%.1f,%.1f) fill18=%s vc=%s'%(label,hx,hy,inF(net,18,hx,hy),b))
    # 同链相邻段共点不算互撞(seg_bad对模型不含本簇新段, 天然干净); 跨簇由后续入模覆盖
    print('%s %s bad=%s'%(label,net,bads))
    if bads: allok=False
    # 入模
    m=dict(mm); m['tracks']=list(mm['tracks'])
    for (lay,x1,y1,x2,y2,W) in segs: m['tracks'].append((net,lay,x1,y1,x2,y2,W))
    m['vias']=list(mm['vias']); m['holes']=list(mm['holes'])
    for (hx,hy) in newholes:
        m['vias'].append((net,hx,hy,15.75)); m['holes'].append((net,hx,hy,11.81))
    # 同模回查: 新hole与已入模新线互撞
    for (hx,hy) in newholes:
        b=vc(m,net,hx,hy)
        # vc对自身孔会报hole自项? via_bad含hole-hole对自身newhole已在holes里 -> dist=0-(11.81+11.81)/2=-11.81 -> t[2]<0 被剔
        if b: print('  POST %s hole recheck=%s'%(label,b))
print('ALL_CLEAN=',allok)
# \$3N471 新线几何(供写入): (3628.3208,-2826.0028)->(3593,-2861)->(3589,-2865.3727) 与旧线对比
mm=dict(m)
mm['tracks']=[t for t in m['tracks'] if not isold(t)]
for cand in [[(3628.32,-2826.00,3593.00,-2861.00),(3593.00,-2861.00,3588.95,-2865.37)],
             [(3628.32,-2826.00,3624.32,-2830.00),(3624.32,-2830.00,3620.32,-2834.00),(3620.32,-2834.00,3600.00,-2854.00),(3600.00,-2854.00,3588.95,-2865.37)]]:
    print('471cand:')
    for (x1,y1,x2,y2) in cand:
        print('  (%.2f,%.2f)->(%.2f,%.2f) %s'%(x1,y1,x2,y2,S(mm,'$3N471',2,x1,y1,x2,y2,10.0)))
