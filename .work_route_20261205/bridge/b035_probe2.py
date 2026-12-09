#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B03-5/B12-2 残网对象定性 + 同层引出压最近主孔探针(逐簇串行入模, W20优先)。只读。"""
import json, os, sys, math
os.environ.setdefault('PYTHONIOENCODING','utf-8')
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT,'work'))
import fills as FIL, exact_clr as X
TARGETS={
 'B03-5_MEMORY': {'+VLED':['284b9212f022dcaf','75f3af4f99996340e13'], 'GND':['c95dfb08711b69b8','2c22f3521d7e8bc7e10','a3bc7f9dfdcf161d','79501d469faa22ffe10']},
 'B12-2_HOSTIO': {'+VLED':['693a5ba61244b4c5e13','75d6548a821abf94'], 'GND':['24b7bb35635db897','f3d253f403d52448e10','fec3fcb1abbea5d1','d228a6c3d69e18cee10']},
}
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

def analyze(board):
    print('==== %s ===='%board)
    snap=json.load(open('.work_route_20261205/bridge/%s_snap_now.json'%board,encoding='utf-8'))
    fixpads(snap); m=buildm(snap)
    fills=FIL.load('.work_route_20261205/dumps_now/%s.json'%board)
    def inF(net,lay,x,y):
        return [i for i,(n,l,r,bb) in enumerate(fills) if n==net and l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y)]
    def S(net,lay,a,b,c,d,W):
        return X.seg_bad(m,net,lay,a,b,c,d,W,extra=0.5)
    tr={str(l.get('primitiveId') or ''):l for l in snap['copper']['lines']}
    comp={c.get('designator'):c for c in snap['components']}
    print('box',m['box'],'lines',len(m['tracks']))
    # 残网对象 -> 几何/焊盘
    pads_of={}
    for des,c in comp.items():
        for p in (c.get('pads') or []):
            pid=str(p.get('primitiveId') or '')
            pads_of.setdefault(pid,[]).append((des,p))
    for net,ids in TARGETS[board].items():
        for oid in ids:
            l=tr.get(oid)
            if l: print(' LINE',oid[:16],net,'L%s'%l.get('layer'),(round(float(l['startX']),2),round(float(l['startY']),2)),'->',(round(float(l['endX']),2),round(float(l['endY']),2)),'W',l.get('lineWidth'))
            elif oid in pads_of:
                for (des,p) in pads_of[oid]:
                    print(' PAD',oid[:16],net,des,'L%s'%p.get('layer'),(round(float(p['x']),2),round(float(p['y']),2)))
            else: print(' UNKNOWN',oid[:16],net)
    # 每残网焊盘 -> 最近同网孔探针 (同层引出)
    # 先汇总残网焊盘坐标
    rem=[]
    for net,ids in TARGETS[board].items():
        for oid in ids:
            if oid in pads_of:
                for (des,p) in pads_of[oid]:
                    rem.append((net,des,float(p['x']),float(p['y']),p.get('layer'),oid))
    vias_by={'+VLED':[],'GND':[],'+5V':[]}
    for v in snap['copper']['vias']:
        n=v.get('net') or ''
        if n in vias_by: vias_by[n].append((float(v['x']),float(v['y']),str(v.get('primitiveId') or '')[:16]))
    LMAIN={'+VLED':[18],'GND':[1,15,17],'+5V':[2,16]}
    for (net,des,x,y,lay,oid) in rem:
        cand=sorted(vias_by[net],key=lambda t: math.hypot(t[0]-x,t[1]-y))[:4]
        print('--- pad %s.%s %s L%s (%.2f,%.2f) ---'%(des,net,oid[:8],lay,x,y))
        for (vx,vy,vid) in cand:
            fl={L:inF(net,L,vx,vy) for L in LMAIN[net]}
            # 三段候选: H stub (x,y)->(vx,y) + V (vx,y)->(vx,vy); 直角V+H; 45直连
            for W in (20.0,10.0,6.0):
                b1=S(net,lay,x,y,vx,y,W); b2=S(net,lay,vx,y,vx,vy,W)
                b3=S(net,lay,x,y,x,vy,W); b4=S(net,lay,x,vy,vx,vy,W)
                b5=S(net,lay,x,y,vx,vy,W)
                print('  via(%.1f,%.1f)d=%.1f fill=%s W%.0f HV=%s/%s VH=%s/%s diag45=%s'%(
                    vx,vy,math.hypot(vx-x,vy-y),fl,W,b1,b2,b3,b4,b5))
        # 新孔候选: 探针就近合法孔位 (焊盘同层 stub 8方向 + viaBad)
        print('  new-hole scan near pad:')
        holes=m['holes']
        for dy in (-18,-12,-6,0,6,12,18):
            for dx in (-18,-12,-6,0,6,12,18):
                if dx==0 and dy==0: continue
                vx,vy=x+dx,y+dy
                badh=[t for t in X.via_bad(m,net,vx,vy,r=7.875,extra=0.5) if not (t[0]=='hole' and t[2]<0)]
                # 剔除自身同位孔项后判
                badd=[t for t in badh if not (t[0]=='via' and math.hypot(t[3]-vx,t[4]-vy)<1)]
                if not badd:
                    fl={L:inF(net,L,vx,vy) for L in LMAIN[net]}
                    segb=S(net,lay,x,y,vx,vy,20.0)
                    print('   hole(%.1f,%.1f) fill=%s segW20diag=%s extra=%s'%(vx,vy,fl,segb,[t for t in badh]))
    # stub 线对象: 同层重叠延伸探针
    for net,ids in TARGETS[board].items():
        for oid in ids:
            l=tr.get(oid)
            if not l: continue
            lay=l.get('layer'); x1,y1,x2,y2=float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY']); W=float(l.get('lineWidth') or 6)
            print('--- stub %s %s L%s (%.2f,%.2f)->(%.2f,%.2f) W%.0f ---'%(oid[:12],net,lay,x1,y1,x2,y2,W))
            if float(l['startY'])==float(l['endY']):
                for ex in (-20,-10,10,20):
                    print('   extX %+d: %s'%(ex,S(net,lay,x2,y2,x2+ex,y2,W)))
            if float(l['startX'])==float(l['endX']):
                for ey in (-20,-10,10,20):
                    print('   extY %+d: %s'%(ey,S(net,lay,x2,y2,x2,y2+ey,W)))

for b in ['B03-5_MEMORY','B12-2_HOSTIO']:
    analyze(b)
