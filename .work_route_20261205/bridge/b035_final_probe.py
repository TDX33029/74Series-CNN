#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-5/B12-2 写入前终验：逐簇串行入模(extra=0.5), 选定几何全量复算。只读。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import fills as FIL, exact_clr as X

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

def verify(board, clusters):
    """clusters: [(label, net, segs[(x1,y1,x2,y2,W)], newholes[(x,y)])] 逐簇串行入模"""
    snap=json.load(open('.work_route_20261205/bridge/%s_snap_now.json'%board,encoding='utf-8'))
    fixpads(snap); m=buildm(snap)
    allsegs=[]; allholes=[]
    print('==== %s ===='%board)
    for (label,net,segs,newholes) in clusters:
        bads=[]
        # 每簇 segs 元组 (lay,x1,y1,x2,y2,W)
        for (lay,x1,y1,x2,y2,W) in segs:
            b=X.seg_bad(m,net,lay,x1,y1,x2,y2,W,extra=0.5)
            if b: bads.append(((lay,x1,y1,x2,y2,W),b))
        for (hx,hy) in newholes:
            b=via_clean(m,net,hx,hy)
            if b: bads.append((('HOLE',hx,hy),b))
        print(' %s %s bad=%s'%(label,net,bads))
        # 入模
        m=dict(m); m['tracks']=list(m['tracks'])
        for (lay,x1,y1,x2,y2,W) in segs: m['tracks'].append((net,lay,x1,y1,x2,y2,W))
        m['vias']=list(m['vias']); m['holes']=list(m['holes'])
        for (hx,hy) in newholes:
            m['vias'].append((net,hx,hy,15.75))
            m['holes'].append((net,hx,hy,11.81))
        allsegs+= [(net,)+s for s in segs]; allholes+=[(net,x,y) for x,y in newholes]
    # 跨簇新线互撞 (同层非同链共点段对)
    print(' -- cross new-new --')
    for i in range(len(allsegs)):
        for j in range(i+1,len(allsegs)):
            n1,l1,a1,b1,c1,d1,w1=allsegs[i]; n2,l2,a2,b2,c2,d2,w2=allsegs[j]
            if l1!=l2 or n1==n2: continue
            # 共点端点<=2mil者跳过(同链)
            pts=[(a1,b1),(c1,d1)]
            if any(math.hypot(px-qx,py-qy)<=2.0 for (px,py) in pts for (qx,qy) in [(a2,b2),(c2,d2)]): continue
            mm=dict(m); mm['tracks']=[(n1,l1,a1,b1,c1,d1,w1)]
            # seg_bad 只查对 base pads/vias/holes + tracks; 用隔离法: 把seg2加入tracks查seg1
            mm['tracks']=[(n2,l2,a2,b2,c2,d2,w2)]
            bad=X.seg_bad(mm,n1,l1,a1,b1,c1,d1,w1,extra=0.5)
            bad=[t for t in bad if t[0]=='track']
            if bad: print('  CX',allsegs[i],allsegs[j],bad)
    print(' holes=',allholes)
    return allsegs,allholes

# B03-5: 簇1 R3008(+VLED L2)+新孔(3478,-908) W10直连; 簇2 Q3007(GND L2)+新孔(3602.4,-2690.6) W20竖; 簇3 Q3005(GND L2)+新孔(3598.4,-840.6) W20横
C035=[
 ('C1_R3008','+VLED',[(2,3458.00,-880.00,3478.00,-908.00,10.0)],[(3478.0,-908.0)]),
 ('C2_Q3007','GND',[(2,3602.40,-2670.60,3602.40,-2690.60,20.0)],[(3602.4,-2690.6)]),
 ('C3_Q3005','GND',[(2,3602.40,-840.60,3598.40,-840.60,20.0)],[(3598.4,-840.6)]),
]
# B12-2: C1 R30113(+VLED L2)+新孔(3599,-1431) W20横; C2 Q20076(GND L2)+新孔(3568.4,-2786.6) W20横; C3 Q12010(GND L2)->既有孔(3570,-488.3) W20 HV(横+竖)
C122=[
 ('C1_R30113','+VLED',[(2,3603.00,-1431.00,3599.00,-1431.00,20.0)],[(3599.0,-1431.0)]),
 ('C2_Q20076','GND',[(2,3572.40,-2786.60,3568.40,-2786.60,20.0)],[(3568.4,-2786.6)]),
 ('C3_Q12010','GND',[(2,3572.40,-520.60,3570.00,-520.60,20.0),(2,3570.00,-520.60,3570.00,-488.30,20.0)],[]),
]
verify('B03-5_MEMORY',C035)
verify('B12-2_HOSTIO',C122)
