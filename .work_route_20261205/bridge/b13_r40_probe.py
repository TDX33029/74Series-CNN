#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B13 r40探针（只读，离线）：24个+VLED焊盘同层直下新孔可行性 + GND Q19_2。
模型: 当前snap(删GND orphan stub 50a127cf后), +VLED新孔需落新L18条目 —— 先按其它板
L18条目存在性假定: 新孔合法性只查孔距/线距(via_bad), 填充落点待r40写入后以原生DRC判定。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X
snap=json.load(open('.work_route_20261205/bridge/B13_LUT_REF_snap_now.json',encoding='utf-8'))
for c in snap['components']:
    for p in c.get('pads') or []:
        if p.get('net')=='GND' and str(c.get('designator') or '')=='Q19':
            print('Q19 GND pad',p.get('pin'),(round(float(p['x']),2),round(float(p['y']),2)),'L',p.get('layer'))
        sh=p.get('shape') or []
        if len(sh)>=3 and isinstance(sh[1],(int,float)) and isinstance(sh[2],(int,float)) and min(sh[1],sh[2])<5 and max(sh[1],sh[2])>=20:
            if str(sh[0]).upper().startswith('OVAL'): p['width']=float(sh[2]); p['height']=float(sh[1])*39.3701
            else: p['width']=float(sh[1])*39.3701; p['height']=float(sh[2])
base=X.build(snap)
# 删orphan stub模型
keep=[]
for ln,(n,lay,x1,y1,x2,y2,w) in zip(snap['copper']['lines'], base['tracks']):
    if str(ln.get('primitiveId') or '').startswith('50a127cf'): continue
    keep.append((n,lay,x1,y1,x2,y2,float(ln.get('lineWidth') or ln.get('width') or 6)))
m={'tracks':keep,'pads':base['pads'],'vias':list(base['vias']),'holes':list(base['holes']),'box':base['box']}
def S(net,lay,a,b,c,d,W,model=None,extra=0.5):
    return X.seg_bad(model or m,net,lay,a,b,c,d,W,extra=extra)
def vc(net,x,y,model=None):
    bad=X.via_bad(model or m,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]
# +VLED焊盘
pads=[]
for c in snap['components']:
    for p in c.get('pads') or []:
        if (p.get('net') or '')=='+VLED':
            pads.append((c.get('designator')+'_'+str(p.get('pin')),float(p['x']),float(p['y']),p.get('layer')))
print('pads',len(pads))
out=[]
for (nm,x,y,lay) in sorted(pads):
    # 新孔候选: 焊盘中心偏移网格
    cands=[]
    for dy in (16,20,24,-16,-20,-24):
        for dx in (0,4,-4,8,-8):
            vx,vy=x+dx,y+dy
            if vc('+VLED',vx,vy): continue
            seg=S('+VLED',2,x,y,vx,vy,20.0) or S('+VLED',2,x,y,vx,y,20.0)
            # HV: 先横再竖
            hv=S('+VLED',2,x,y,vx,y,20.0) or S('+VLED',2,vx,y,vx,vy,20.0)
            vh=S('+VLED',2,x,y,x,vy,20.0) or S('+VLED',2,x,vy,vx,vy,20.0)
            if not hv or not vh:
                cands.append((math.hypot(dx,dy),vx,vy,hv,vh))
    cands.sort()
    print(nm,'L%s'%(lay),(round(x,2),round(y,2)),'cands',len(cands),cands[:2])
    out.append({'pad':nm,'x':x,'y':y,'cands':cands[:3]})
json.dump(out,open('.work_route_20261205/bridge/B13_r40_probe.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
# GND Q19
q=[(float(p['x']),float(p['y'])) for c in snap['components'] if c.get('designator')=='Q19' for p in c.get('pads') or [] if (p.get('net') or '')=='GND']
for (x,y) in q:
    print('Q19 pad (%.2f,%.2f)'%(x,y))
    gnds=[(float(v['x']),float(v['y'])) for v in snap['copper']['vias'] if (v.get('net') or '')=='GND']
    for (vx,vy) in sorted(gnds,key=lambda t: math.hypot(t[0]-x,t[1]-y))[:3]:
        print('  via(%.1f,%.1f) HV20=%s|%s VH20=%s|%s'%(vx,vy,
          S('GND',2,x,y,vx,y,20.0),S('GND',2,vx,y,vx,vy,20.0),
          S('GND',2,x,y,x,vy,20.0),S('GND',2,x,vy,vx,vy,20.0)))
