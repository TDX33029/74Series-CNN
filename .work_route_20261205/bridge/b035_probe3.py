#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-5/B12-2 探针3：残网焊盘/stub -> 最近主孔路由 + 新孔扫描。只读, 结果落盘。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import fills as FIL, exact_clr as X
from collections import Counter

TARGETS={
 'B03-5_MEMORY': {'+VLED':['284b9212f022dcaf','75f3af4f99996340e13'], 'GND':['c95dfb08711b69b8','2c22f3521d7e8bc7e10','a3bc7f9dfdcf161d','79501d469faa22ffe10']},
 'B12-2_HOSTIO': {'+VLED':['693a5ba61244b4c5e13','75d6548a821abf94'], 'GND':['24b7bb35635db897','f3d253f403d52448e10','fec3fcb1abbea5d1','d228a6c3d69e18cee10']},
}
LMAIN={'+VLED':[18],'GND':[1,15,17],'+5V':[2,16]}

def fixpads(snap):
    for c in snap['components']:
        for p in c.get('pads') or []:
            sh=p.get('shape') or []
            if len(sh)>=3 and isinstance(sh[1],(int,float)) and isinstance(sh[2],(int,float)) and min(sh[1],sh[2])<5 and max(sh[1],sh[2])>=20:
                if str(sh[0]).upper().startswith('OVAL'): p['width']=float(sh[2]); p['height']=float(sh[1])*39.3701
                else: p['width']=float(sh[1])*39.3701; p['height']=float(sh[2])

def buildm(snap):
    base=X.build(snap)
    m={'tracks':[],'pads':base['pads'],'vias':list(base['vias']),'holes':list(base['holes']),'box':base['box']}
    for ln,(n,lay,x1,y1,x2,y2,w) in zip(snap['copper']['lines'], base['tracks']):
        m['tracks'].append((n,lay,x1,y1,x2,y2,float(ln.get('lineWidth') or ln.get('width') or 6)))
    return m

def via_clean(m,net,x,y):
    """新孔合法性: via_bad 空(剔同位自报项需看原始)。返回bad列表。"""
    bad=X.via_bad(m,net,x,y,r=7.875,extra=0.5)
    out=[]
    for t in bad:
        if t[0]=='hole' and len(t)>2 and t[2]<0: continue
        out.append(t)
    return out

def analyze(board,out):
    def P(s): out.append(s)
    P('==== %s ===='%board)
    snap=json.load(open('.work_route_20261205/bridge/%s_snap_now.json'%board,encoding='utf-8'))
    fixpads(snap); m=buildm(snap)
    fills=FIL.load('.work_route_20261205/dumps_now/%s.json'%board)
    def inF(net,lay,x,y):
        return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
    # 条目焊盘计数 -> 主条目
    cnt=Counter()
    for c in snap['components']:
        for p in (c.get('pads') or []):
            net=p.get('net') or ''
            if net not in ('+VLED','GND'): continue
            x,y=float(p['x']),float(p['y'])
            for lay in LMAIN[net]:
                for i in inF(net,lay,x,y): cnt[(net,lay,i)]+=1
    P('entry pad counts: %s'%dict(cnt.most_common(12)))
    def S(net,lay,a,b,c,d,W):
        return X.seg_bad(m,net,lay,a,b,c,d,W,extra=0.5)
    tr={str(l.get('primitiveId') or ''):l for l in snap['copper']['lines']}
    pads_of={}
    for c in snap['components']:
        for p in (c.get('pads') or []):
            pads_of.setdefault(str(p.get('primitiveId') or ''),[]).append((c.get('designator'),p.get('pin'),p))
    vias_by={'+VLED':[],'GND':[],'+5V':[]}
    for v in snap['copper']['vias']:
        n=v.get('net') or ''
        if n in vias_by: vias_by[n].append((float(v['x']),float(v['y']),str(v.get('primitiveId') or '')))
    # 残网对象清单
    P('--- objects ---')
    objs=[]
    for net,ids in TARGETS[board].items():
        for oid in ids:
            l=tr.get(oid)
            if l:
                P(' LINE %s %s L%s (%.2f,%.2f)->(%.2f,%.2f) W%s'%(oid[:16],net,l.get('layer'),float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY']),l.get('lineWidth')))
                objs.append(('line',net,oid,l))
            for (des,pin,p) in pads_of.get(oid,[]):
                P(' PAD %s %s %s.%s L%s (%.2f,%.2f)'%(oid[:16],net,des,pin,p.get('layer'),float(p['x']),float(p['y'])))
                objs.append(('pad',net,oid,(des,pin,p)))
    # 每焊盘/每stub端点 -> 既有孔路由探针
    def try_routes(net,lay,x,y,label):
        P('--- routes %s %s L%s (%.2f,%.2f) ---'%(label,net,lay,x,y))
        cand=sorted(vias_by[net],key=lambda t: math.hypot(t[0]-x,t[1]-y))[:5]
        for (vx,vy,vid) in cand:
            fl={L:inF(net,L,vx,vy) for L in LMAIN[net]}
            for W in (20.0,10.0):
                hv1=S(net,lay,x,y,vx,y,W); hv2=S(net,lay,vx,y,vx,vy,W)
                vh1=S(net,lay,x,y,x,vy,W); vh2=S(net,lay,x,vy,vx,vy,W)
                d45=S(net,lay,x,y,vx,vy,W) if abs(abs(vx-x)-abs(vy-y))<0.6 else None
                P('  via(%.1f,%.1f)d=%.1f fill=%s W%.0f HV=%s|%s VH=%s|%s 45=%s'%(vx,vy,math.hypot(vx-x,vy-y),fl,W,hv1,hv2,vh1,vh2,d45))
    def newhole_scan(net,lay,x,y,label):
        P('--- newhole scan %s %s L%s (%.2f,%.2f) ---'%(label,net,lay,x,y))
        hits=[]
        for dy in range(-40,41,4):
            for dx in range(-40,41,4):
                if dx==0 and dy==0: continue
                vx,vy=x+dx,y+dy
                if via_clean(m,net,vx,vy): continue
                fl={L:inF(net,L,vx,vy) for L in LMAIN[net]}
                if not any(fl.values()): continue
                seg20=S(net,lay,x,y,vx,vy,20.0)
                seg10=S(net,lay,x,y,vx,vy,10.0) if seg20 else seg20
                hv20=(S(net,lay,x,y,vx,y,20.0),S(net,lay,vx,y,vx,vy,20.0))
                hits.append((math.hypot(dx,dy),vx,vy,fl,seg20,seg10,hv20))
        hits.sort()
        for (d,vx,vy,fl,s20,s10,hv) in hits[:8]:
            P('  NH(%.1f,%.1f)d=%.1f fill=%s seg20=%s seg10=%s HV20=%s'%(vx,vy,d,fl,s20,s10,hv))
        if not hits: P('  (none)')
    for (kind,net,oid,data) in objs:
        if kind=='pad':
            des,pin,p=data; x,y=float(p['x']),float(p['y']); lay=p.get('layer')
            try_routes(net,lay,x,y,'%s.%s'%(des,pin))
            newhole_scan(net,lay,x,y,'%s.%s'%(des,pin))
        else:
            l=data; lay=l.get('layer')
            x1,y1,x2,y2=float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY'])
            try_routes(net,lay,x2,y2,'stubEnd %s'%oid[:12])
            newhole_scan(net,lay,x2,y2,'stubEnd %s'%oid[:12])

out=[]
for b in ['B03-5_MEMORY','B12-2_HOSTIO']:
    analyze(b,out)
txt='\n'.join(out)
open('.work_route_20261205/bridge/B035_B122_probe3.txt','w',encoding='utf-8').write(txt)
print(txt[:12000])
print('... total chars',len(txt))
