#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通用批量探针：给定板+残网对象集合，逐对象定性并探同层引出。
用法: python batch_probe.py <board> <net:obj,obj;net:obj,...>  结果落盘 bridge/<board>_probe.txt 并打印摘要。
对象为 primitiveId 前缀(>=8)或 Designator_Pin(定位焊盘)。焊盘多pin共前缀时按坐标区分。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import fills as FIL, exact_clr as X
from collections import Counter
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
    bad=X.via_bad(m,net,x,y,r=7.875,extra=0.5)
    return [t for t in bad if not (t[0]=='hole' and len(t)>2 and t[2]<0)]

def main(board, spec):
    out=[]
    def P(s): out.append(str(s))
    snap=json.load(open('.work_route_20261205/bridge/%s_snap_now.json'%board,encoding='utf-8'))
    fixpads(snap); m=buildm(snap)
    fills=FIL.load('.work_route_20261205/dumps_now/%s.json'%board)
    def inF(net,lay,x,y):
        return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
    cnt=Counter()
    for c in snap['components']:
        for p in (c.get('pads') or []):
            net=p.get('net') or ''
            if net not in ('+VLED','GND','+5V'): continue
            x,y=float(p['x']),float(p['y'])
            for lay in LMAIN[net]:
                for i in inF(net,lay,x,y): cnt[(net,lay,i)]+=1
    P('==== %s box=%s lines=%d vias=%d comps=%d'%(board,m['box'],len(m['tracks']),len(snap['copper']['vias']),len(snap['components'])))
    P('entry pad counts: %s'%dict(cnt.most_common(16)))
    def S(net,lay,a,b,c,d,W,model=None):
        return X.seg_bad(model or m,net,lay,a,b,c,d,W,extra=0.5)
    tr={str(l.get('primitiveId') or ''):l for l in snap['copper']['lines']}
    vi={str(v.get('primitiveId') or ''):v for v in snap['copper']['vias']}
    pads_by_pid={}
    for c in snap['components']:
        for p in (c.get('pads') or []):
            pads_by_pid.setdefault(str(p.get('primitiveId') or ''),[]).append((c.get('designator'),p.get('pin'),p))
    by_des={}
    for c in snap['components']:
        for p in (c.get('pads') or []):
            by_des.setdefault((c.get('designator'),str(p.get('pin') or '')),(c,p))
    vias_by={'+VLED':[],'GND':[],'+5V':[]}
    for v in snap['copper']['vias']:
        n=v.get('net') or ''
        if n in vias_by: vias_by[n].append((float(v['x']),float(v['y']),str(v.get('primitiveId') or '')))
    # 解析 spec -> 对象 [(net,kind,data,label)]
    objs=[]
    for part in spec.split(';'):
        if ':' not in part: continue
        net,ids=part.split(':',1)
        for oid in ids.split(','):
            oid=oid.strip()
            if not oid: continue
            hit=None
            for pid,l in tr.items():
                if pid.startswith(oid): hit=('line',l); break
            if hit is None:
                for pid,v in vi.items():
                    if pid.startswith(oid): hit=('via',v); break
            if hit is None:
                # Designator_Pin 形式
                if '_' in oid:
                    # pin 在末尾下划线后? 形如 R4014_1 / Q3009_2: designator=R4014 pin=1
                    des,pin=oid.rsplit('_',1)
                    if (des,pin) in by_des: hit=('pad',by_des[(des,pin)][1]); break
                for pid,plist in pads_by_pid.items():
                    if pid.startswith(oid):
                        hit=('padmulti',plist); break
            if hit is None: P(' !! UNK %s/%s'%(net,oid)); continue
            objs.append((net,oid,hit))
    def try_routes(net,lay,x,y,label):
        P('--- routes %s %s L%s (%.2f,%.2f) ---'%(label,net,lay,x,y))
        cand=sorted(vias_by.get(net,[]),key=lambda t: math.hypot(t[0]-x,t[1]-y))[:5]
        for (vx,vy,vid) in cand:
            fl={L:inF(net,L,vx,vy) for L in LMAIN.get(net,[])}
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
                fl={L:inF(net,L,vx,vy) for L in LMAIN.get(net,[])}
                if not any(fl.values()): continue
                hits.append((math.hypot(dx,dy),vx,vy,fl,S(net,lay,x,y,vx,vy,20.0),S(net,lay,x,y,vx,vy,10.0)))
        hits.sort()
        for (d,vx,vy,fl,s20,s10) in hits[:6]:
            P('  NH(%.1f,%.1f)d=%.1f fill=%s seg20=%s seg10=%s'%(vx,vy,d,fl,s20,s10))
        if not hits: P('  (none)')
    for (net,oid,hit) in objs:
        kind,data=hit
        if kind=='line':
            l=data; lay=l.get('layer')
            x1,y1,x2,y2=float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY'])
            P('LINE %s %s L%s (%.2f,%.2f)->(%.2f,%.2f) W%s'%(oid[:12],net,lay,x1,y1,x2,y2,l.get('lineWidth')))
            # 两端点都探(端点1通常压焊盘,端点2自由)
            try_routes(net,lay,x1,y1,'lineA %s'%oid[:12]); newhole_scan(net,lay,x1,y1,'lineA %s'%oid[:12])
            try_routes(net,lay,x2,y2,'lineB %s'%oid[:12]); newhole_scan(net,lay,x2,y2,'lineB %s'%oid[:12])
        elif kind=='via':
            v=data; P('VIA %s %s (%.2f,%.2f) d%s h%s'%(oid[:12],net,float(v['x']),float(v['y']),v.get('diameter'),v.get('holeDiameter')))
        elif kind=='pad':
            p=data; x,y=float(p['x']),float(p['y']); lay=p.get('layer')
            des=None
            for dd,plist in pads_by_pid.items():
                for (d0,pin,p0) in plist:
                    if p0 is p: des=d0
            P('PAD %s %s %s L%s (%.2f,%.2f)'%(oid[:12],net,des,lay,x,y))
            try_routes(net,lay,x,y,'pad %s'%oid[:12]); newhole_scan(net,lay,x,y,'pad %s'%oid[:12])
        elif kind=='padmulti':
            for (des,pin,p) in data:
                P('PADMULTI %s %s %s.%s L%s (%.2f,%.2f)'%(oid[:12],net,des,pin,p.get('layer'),float(p['x']),float(p['y'])))
    txt='\n'.join(out)
    fn='.work_route_20261205/bridge/%s_probe.txt'%board
    open(fn,'w',encoding='utf-8').write(txt)
    print(txt[:9000])
    print('... [saved %s chars=%d]'%(fn,len(txt)))

if __name__=='__main__':
    main(sys.argv[1], sys.argv[2])
