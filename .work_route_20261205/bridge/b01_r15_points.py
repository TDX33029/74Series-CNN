#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 r15 公共点连通图（只读）：
边规则（按原生 Connection 判定反推）：
- track-track: 同层端点精确重合(1mil) 或 一端点在另一线段上(1mil)
- track-pad: TH垫任意层端点在垫内; SMD垫同层端点在垫内
- track-via: via任意层, 线端点到孔心<=outerR(12) 且线段穿孔心的情形另核
- via-via: 同坐标(1mil)
- track-fill/via-fill/pad-fill 不直接连(填充靠已有几何相交判定, 见 r14 的 comp0-main)
分量按端点精确点聚类(Dijkstra 图)。输出每网含原生未连对象的分量。
"""
import json, os, sys, math
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT); sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X

SNAP='.work_route_20261205/bridge/B01_SUPERVISOR_snap_now.json'
UNC_TRACKS={'90d3b0f2d70a0b51','becced2d83806ef7','6cd11e211f5dfdad','3c010f8285abfe5f',
 '0abb9c444766c3ec','7f2f085024a81577','6d8ea41cbf676da2','4b78b216ca032d3e'}
UNC_PADS={'0e14587d1ac5394be62','0e14587d1ac5394be66'}

def seg_pt(x1,y1,x2,y2,px,py): return X.seg_pt(x1,y1,x2,y2,px,py)

def main():
    snap=json.load(open(SNAP,encoding='utf-8'))
    tracks=[(str(l.get('primitiveId') or ''), l.get('net') or '', int(l.get('layer') or 1),
             float(l['startX']),float(l['startY']),float(l['endX']),float(l['endY']),float(l.get('lineWidth') or 6)) for l in snap['copper']['lines']]
    vias=[(str(v.get('primitiveId') or ''), v.get('net') or '', float(v['x']),float(v['y']),float(v.get('diameter') or 24)) for v in snap['copper']['vias']]
    pads=[]
    for c in snap['components']:
        for p in c.get('pads') or []:
            pads.append((str(p.get('primitiveId') or ''), c.get('designator'), p.get('net') or '', int(p.get('layer') or 0), float(p['x']),float(p['y']), p))
    for net in ['+5V','GND','+VLED']:
        tn=[t for t in tracks if t[1]==net]; vn=[v for v in vias if v[1]==net]; pn=[p for p in pads if p[2]==net]
        nodes=[('T',t[0]) for t in tn]+[('V',v[0]) for v in vn]+[('P',p[0]) for p in pn]
        idx={k:i for i,k in enumerate(nodes)}
        parent=list(range(len(nodes)))
        def find(a):
            while parent[a]!=a: parent[a]=parent[parent[a]]; a=parent[a]
            return a
        def union(a,b):
            ra,rb=find(a),find(b)
            if ra!=rb: parent[ra]=rb
        def pt_on_seg(px,py,x1,y1,x2,y2,tol=1.0): return seg_pt(x1,y1,x2,y2,px,py)<=tol
        def pt_in_pad(px,py,p):
            # p=(pid,des,net,play,x,y,raw)
            q={'x':p[4],'y':p[5],'width':p[6].get('width') or 10,'height':p[6].get('height') or 10}
            sh=p[6].get('shape') or []; kind='rect'
            if sh and isinstance(sh[0],str):
                t0=sh[0].upper()
                if t0.startswith('ELLIPSE') or t0.startswith('CIRCLE'): kind='ellipse'
                elif t0.startswith('OVAL'): kind='oval'
            return X.pad_dist((p[2],0 if p[3]==12 else p[3],p[4],p[5],float(q['width']),float(q['height']),kind),px,py)<=1.0
        # track-track
        for i,a in enumerate(tn):
            for j in range(i+1,len(tn)):
                b=tn[j]
                if a[2]!=b[2]: continue
                hit=False
                for (px,py) in [(a[3],a[4]),(a[5],a[6])]:
                    if pt_on_seg(px,py,b[3],b[4],b[5],b[6]): hit=True; break
                if not hit:
                    for (px,py) in [(b[3],b[4]),(b[5],b[6])]:
                        if pt_on_seg(px,py,a[3],a[4],a[5],a[6]): hit=True; break
                if hit: union(idx[('T',a[0])],idx[('T',b[0])])
        # track-pad
        for a in tn:
            for p in pn:
                th = (p[3]==12)
                if not th and a[2]!=p[3]: continue
                if pt_in_pad(a[3],a[4],p) or pt_in_pad(a[5],a[6],p): union(idx[('T',a[0])],idx[('P',p[0])])
        # track-via / via-via
        for a in tn:
            for v in vn:
                r=v[4]/2.0
                if math.hypot(a[3]-v[2],a[4]-v[3])<=r+1.0 or math.hypot(a[5]-v[2],a[6]-v[3])<=r+1.0 or seg_pt(a[3],a[4],a[5],a[6],v[2],v[3])<=1.0:
                    union(idx[('T',a[0])],idx[('V',v[0])])
        for i,a in enumerate(vn):
            for b in vn[i+1:]:
                if math.hypot(a[2]-b[2],a[3]-b[3])<=1.0: union(idx[('V',a[0])],idx[('V',b[0])])
        # pad-via (TH pad hole sits on via? check center dist <= pad hole R?) count center<=2
        for p in pn:
            if p[3]!=12: continue
            for v in vn:
                if math.hypot(p[4]-v[2],p[5]-v[3])<=2.0: union(idx[('P',p[0])],idx[('V',v[0])])
        comps={}
        for k,i in idx.items(): comps.setdefault(find(i),[]).append(k)
        cl=sorted(comps.values(),key=lambda c:(-sum(1 for t,_ in c if t=='P'),-len(c)))
        print('=== %s tracks=%d vias=%d pads=%d comps=%d'%(net,len(tn),len(vn),len(pn),len(cl)))
        padmap={p[0]:p for p in pn}; trkmap={t[0]:t for t in tn}; viamap={v[0]:v for v in vn}
        for ci,c in enumerate(cl):
            ps=[x for t,x in c if t=='P']; ts=[x for t,x in c if t=='T']; vs=[x for t,x in c if t=='V']
            unc=[t for t in ts if t in UNC_TRACKS]+[p for p in ps if p in UNC_PADS]
            if ci<6 or unc:
                print(' comp%d pads=%d tracks=%d vias=%d unc=%s'%(ci,len(ps),len(ts),len(vs),unc))
                if ci<3 or unc:
                    print('   pads:',[(padmap[p][1],round(padmap[p][4]),round(padmap[p][5])) for p in ps])
                    if unc:
                        for t in ts:
                            if t in UNC_TRACKS: print('   UNC-TRACK',t,trkmap[t][2],(round(trkmap[t][3],1),round(trkmap[t][4],1)),'->',(round(trkmap[t][5],1),round(trkmap[t][6],1)))
                        for p in ps:
                            if p in UNC_PADS: print('   UNC-PAD',p,padmap[p][1],(padmap[p][4],padmap[p][5]))
                        print('   vias:',[(v,(round(viamap[v][2],1),round(viamap[v][3],1))) for v in vs])
                        # endpoints of unc tracks
                        for t in ts:
                            if t in UNC_TRACKS:
                                a=trkmap[t]; print('   ep %s A=(%.2f,%.2f) B=(%.2f,%.2f) L%d'%(t,a[3],a[4],a[5],a[6],a[2]))
if __name__=='__main__': main()
