#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 r14 离线连通分量分析（只读，不写EDA）：
节点 = 电源网 pads/tracks/vias/fill条目；边 = 铜面相交（含线宽/孔径缓冲）。
按网找主分量（焊盘最多），列出含原生未连对象的分量，并搜索桥候选：
源点(分量铜上) -> 直线段(45deg允许) -> 新孔(dia15.75) 落在主分量填充条目内。
输出 JSON: B01_SUPERVISOR_r14_components.json
"""
import json, os, sys, math
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT); sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X, fills as FIL
from shapely.geometry import LineString, Point, Polygon, MultiPolygon, box
from shapely import affinity

SNAP='.work_route_20261205/bridge/B01_SUPERVISOR_snap_now.json'
DUMP='.work_route_20261205/dumps_now/B01_SUPERVISOR.json'
UNC_TRACKS={
 '90d3b0f2d70a0b51':'+5V','becced2d83806ef7':'+5V',
 '6cd11e211f5dfdad':'+VLED','3c010f8285abfe5f':'+VLED','0abb9c444766c3ec':'+VLED',
 '7f2f085024a81577':'+VLED','6d8ea41cbf676da2':'+VLED',
}
UNC_PADS={'0e14587d1ac5394be62':'U1024_15','0e14587d1ac5394be66':'U1024_13'}
NEW_VIAS_TO_SMALLEN={'767075b43c1d50f2':'+5V','01a2ab8e91038cc5':'GND'}

def fix2(snap):
    for c in snap['components']:
        for p in c.get('pads') or []:
            sh=p.get('shape') or []
            if len(sh)>=3 and isinstance(sh[1],(int,float)) and isinstance(sh[2],(int,float)) and min(sh[1],sh[2])<5 and max(sh[1],sh[2])>=20:
                if str(sh[0]).upper().startswith('OVAL'): p['width']=float(sh[2]); p['height']=float(sh[1])*39.3701
                else: p['width']=float(sh[1])*39.3701; p['height']=float(sh[2])

def pad_geom(p):
    x,y=float(p['x']),float(p['y']); w=float(p.get('width') or 10); h=float(p.get('height') or 10)
    sh=p.get('shape') or []; kind='rect'
    if sh and isinstance(sh[0],str):
        t0=sh[0].upper()
        if t0.startswith('ELLIPSE') or t0.startswith('CIRCLE'): kind='ellipse'
        elif t0.startswith('OVAL'): kind='oval'
    if kind=='ellipse':
        return affinity.translate(affinity.scale(Point(0,0).buffer(1.0,resolution=24), w/2.0, h/2.0, origin=(0,0)), x, y)
    if kind=='oval':
        a,b=w/2.0,h/2.0
        if a>=b: return LineString([(x-(a-b),y),(x+(a-b),y)]).buffer(b,resolution=12)
        return LineString([(x,y-(b-a)),(x,y+(b-a))]).buffer(a,resolution=12)
    return box(x-w/2.0,y-h/2.0,x+w/2.0,y+h/2.0)

def fill_geom(rings):
    try:
        g=Polygon(rings[0], holes=[r for r in rings[1:] if len(r)>=3])
        if not g.is_valid: g=g.buffer(0)
        return g
    except Exception:
        return None

def main():
    snap=json.load(open(SNAP,encoding='utf-8')); fix2(snap)
    base=X.build(snap)
    model={'tracks':[],'pads':base['pads'],'vias':list(base['vias']),'holes':list(base['holes']),'box':base['box']}
    for ln,(n,lay,x1,y1,x2,y2,w) in zip(snap['copper']['lines'], base['tracks']):
        model['tracks'].append((n,lay,x1,y1,x2,y2,float(ln.get('lineWidth') or ln.get('width') or 6)))
    fills=FIL.load(DUMP)
    fill_geoms=[fill_geom(r) for (_n,_l,r,_b) in fills]
    # 索引
    pad_by_id={}   # pid -> (designator, pin/net, layer_raw, x,y, geom, net)
    for c in snap['components']:
        for p in c.get('pads') or []:
            pid=str(p.get('primitiveId') or '')
            pad_by_id[pid]=(c.get('designator'), p.get('net') or '', int(p.get('layer') or 0), float(p['x']), float(p['y']), pad_geom(p))
    track_by_id={}
    for ln in snap['copper']['lines']:
        pid=str(ln.get('primitiveId') or '')
        g=LineString([(float(ln['startX']),float(ln['startY'])),(float(ln['endX']),float(ln['endY']))]).buffer(float(ln.get('lineWidth') or 6)/2.0,resolution=4)
        track_by_id[pid]=(ln.get('net') or '', int(ln.get('layer') or 1), float(ln['startX']),float(ln['startY']),float(ln['endX']),float(ln['endY']), g)
    via_by_id={}
    for v in snap['copper']['vias']:
        pid=str(v.get('primitiveId') or '')
        dia=float(v.get('diameter') or 24)
        via_by_id[pid]=(v.get('net') or '', float(v['x']), float(v['y']), dia, Point(float(v['x']),float(v['y'])).buffer(dia/2.0,resolution=16))
    # pad layer0 = TH(原始12) -> 任意层
    def pad_layers(pl):
        return None if pl==12 else pl
    nets=['+5V','GND','+VLED']
    report={}
    for net in nets:
        nodes=[]  # (kind, key, geom, layer_or_None_for_via, meta)
        for pid,(des,pn,pl,x,y,g) in pad_by_id.items():
            if pn==net: nodes.append(('pad',pid,g,pad_layers(pl),{'des':des,'x':x,'y':y,'play':pl}))
        for pid,(tn,lay,x1,y1,x2,y2,g) in track_by_id.items():
            if tn==net: nodes.append(('track',pid,g,lay,{'x1':x1,'y1':y1,'x2':x2,'y2':y2}))
        for pid,(vn,x,y,dia,g) in via_by_id.items():
            if vn==net: nodes.append(('via',pid,g,None,{'x':x,'y':y,'dia':dia}))
        for i,(fn,fl,_r,_b) in enumerate(fills):
            if fn==net and fill_geoms[i] is not None: nodes.append(('fill',i,fill_geoms[i],fl,{}))
        parent=list(range(len(nodes)))
        def find(a):
            while parent[a]!=a: parent[a]=parent[parent[a]]; a=parent[a]
            return a
        def union(a,b):
            ra,rb=find(a),find(b)
            if ra!=rb: parent[ra]=rb
        def layer_ok(i,j):
            ki,lj_i=nodes[i][0],nodes[i][3]; kj,lj_j=nodes[j][0],nodes[j][3]
            # via 节点 layer None -> 与任意层相通; pad TH layer None 同理(已映射)
            if lj_i is None or lj_j is None: return True
            return lj_i==lj_j
        # 保证: pad映射 TH->None, SMD->层; track/fill 层整型; via None
        n=len(nodes)
        for i in range(n):
            gi=nodes[i][2]
            if gi is None or gi.is_empty: continue
            for j in range(i+1,n):
                if not layer_ok(i,j): continue
                gj=nodes[j][2]
                if gj is None or gj.is_empty: continue
                # bbox 预筛
                if gi.bounds[2]<gj.bounds[0]-1 or gj.bounds[2]<gi.bounds[0]-1 or gi.bounds[3]<gj.bounds[1]-1 or gj.bounds[3]<gi.bounds[1]-1: continue
                try:
                    if gi.intersects(gj): union(i,j)
                except Exception: pass
        comps={}
        for idx in range(n): comps.setdefault(find(idx),[]).append(idx)
        comp_list=[]
        for root,idxs in comps.items():
            pads=[nodes[k][1] for k in idxs if nodes[k][0]=='pad']
            comp_list.append({'root':root,'idxs':idxs,'npads':len(pads),'pads':pads,
                'tracks':[nodes[k][1] for k in idxs if nodes[k][0]=='track'],
                'vias':[nodes[k][1] for k in idxs if nodes[k][0]=='via'],
                'fills':[nodes[k][1] for k in idxs if nodes[k][0]=='fill']})
        comp_list.sort(key=lambda c:(-c['npads'],-len(c['idxs'])))
        main_root=comp_list[0]['root'] if comp_list else None
        print('=== %s nodes=%d comps=%d main(root=%s pads=%d tracks=%d fills=%s)'%(net,n,len(comp_list),main_root,comp_list[0]['npads'] if comp_list else 0,len(comp_list[0]['tracks']) if comp_list else 0,comp_list[0]['fills'][:10] if comp_list else []))
        for ci,c in enumerate(comp_list):
            tag='MAIN' if c['root']==main_root else ''
            unc_here=[t for t in c['tracks'] if t in UNC_TRACKS]+[p for p in c['pads'] if p in UNC_PADS]
            print(' comp%d %s pads=%d tracks=%d vias=%d fills=%d unc=%s'%(ci,tag,c['npads'],len(c['tracks']),len(c['vias']),len(c['fills']),unc_here))
            if c['npads']<=6 and not unc_here:
                print('   pads:',[(pad_by_id[p][0],p[:8]) for p in c['pads']])
            if unc_here:
                print('   all pads:',[(pad_by_id[p][0],round(pad_by_id[p][3]),round(pad_by_id[p][4])) for p in c['pads']])
                print('   tracks:',[(t, track_by_id[t][1], [round(v) for v in track_by_id[t][2:6]]) for t in c['tracks']])
                print('   vias:',[(v, [round(via_by_id[v][1]),round(via_by_id[v][2])]) for v in c['vias']])
        report[net]={'main_root':main_root,'comps':[{'npads':c['npads'],'pads':c['pads'],'tracks':c['tracks'],'vias':c['vias'],'fills':c['fills']} for c in comp_list]}
    json.dump(report,open('.work_route_20261205/bridge/B01_SUPERVISOR_r14_components.json','w',encoding='utf-8'),ensure_ascii=False,indent=1)
    print('saved components json')

if __name__=='__main__': main()
