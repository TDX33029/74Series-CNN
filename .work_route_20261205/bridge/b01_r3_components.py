#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B01 r3 连通分量模型（离线）：按真实触碰规则把 pads/tracks/vias/fills 并查集分岛，
与原生 DRC Connection 报告集对齐验证。输出各网岛清单到 B01_SUPERVISOR_r3_islands.json。
触碰规则（同网才算连通边）：
 pad-track: seg_pad_dist<=0 且层匹配(TH 任意层; SMD 仅本层)
 pad-via: pad_dist(via中心)<=7.875
 track-via: seg_pt<=w/2+7.875
 track-track: 同层 seg_seg<=(w1+w2)/2
 via-via: 中心距<=15.75
 pad/track/via-fill: FIL.inside(中心/端点/采样点)
"""
import json, os, sys, math
from collections import defaultdict, Counter
ROOT='D:/Document/tempPrj/74Series-CNN'; os.chdir(ROOT); sys.path.insert(0, os.path.join(ROOT,'work'))
import exact_clr as X, fills as FIL

def fix(snap):
    for c in snap['components']:
        for p in c.get('pads') or []:
            sh=p.get('shape') or []
            if len(sh)>=3 and isinstance(sh[1],(int,float)) and isinstance(sh[2],(int,float)) and min(sh[1],sh[2])<5 and max(sh[1],sh[2])>=20:
                if str(sh[0]).upper().startswith('OVAL'): p['width']=float(sh[2]); p['height']=float(sh[1])*39.3701
                else: p['width']=float(sh[1])*39.3701; p['height']=float(sh[2])

snap=json.load(open('.work_route_20261205/bridge/B01_SUPERVISOR_snap_now.json')); fix(snap)
fills=FIL.load('.work_route_20261205/dumps_now/B01_SUPERVISOR.json')

class UF:
    def __init__(self): self.p={}
    def find(self,x):
        p=self.p
        while p.setdefault(x,x)!=x:
            p[x]=p[p[x]]; x=p[x]
        return x
    def union(self,a,b):
        ra,rb=self.find(a),self.find(b)
        if ra!=rb: self.p[ra]=rb

def laymatch(padlay,lay):
    return padlay==0 or padlay==lay

def build_net(net):
    uf=UF()
    pads=[]; tracks=[]; vias=[]
    for c in snap['components']:
        for p in c.get('pads') or []:
            if (p.get('net') or '')!=net: continue
            lay=int(p.get('layer') or 0)
            pads.append({'id':str(p.get('primitiveId') or ''),'des':c.get('designator'),'num':str(p.get('number') or p.get('padNumber') or ''),
                         'x':float(p['x']),'y':float(p['y']),'w':float(p.get('width') or 10),'h':float(p.get('height') or 10),
                         'lay':0 if lay==12 else lay,'kind':('oval' if str((p.get('shape') or [''])[0]).upper().startswith('OVAL') else 'ellipse' if str((p.get('shape') or [''])[0]).upper().startswith(('ELLIPSE','CIRCLE')) else 'rect')})
    for ln in snap['copper']['lines']:
        if (ln.get('net') or '')!=net: continue
        tracks.append({'id':str(ln.get('primitiveId') or ''),'lay':int(ln.get('layer') or 1),
                       'x1':float(ln['startX']),'y1':float(ln['startY']),'x2':float(ln['endX']),'y2':float(ln['endY']),
                       'w':float(ln.get('lineWidth') or ln.get('width') or 6)})
    for v in snap['copper']['vias']:
        if (v.get('net') or '')!=net: continue
        vias.append({'id':str(v.get('primitiveId') or ''),'x':float(v['x']),'y':float(v['y']),'r':float(v.get('diameter') or 24)/2.0})
    ents=[(i,l,r,bb) for i,(n,l,r,bb) in enumerate(fills) if n==net]
    def inside(lay,x,y):
        return any(l==lay and FIL.inside([(n,l,r,bb)],n,l,x,y) for (n,l,r,bb) in ents)
    # 节点命名
    for i,p in enumerate(pads): uf.find(('pad',i))
    for i,t in enumerate(tracks): uf.find(('trk',i))
    for i,v in enumerate(vias): uf.find(('via',i))
    for i,(ei,l,r,bb) in enumerate(ents): uf.find(('fil',ei))
    # pad-track
    for i,p in enumerate(pads):
        pt=(net,p['lay'] if p['lay'] else 1,p['x'],p['y'],p['w'],p['h'],p['kind'])
        for j,t in enumerate(tracks):
            if not laymatch(p['lay'],t['lay']): continue
            if abs(p['x']-(t['x1']+t['x2'])/2)>abs(t['x2']-t['x1'])/2+p['w']/2+30: continue
            if abs(p['y']-(t['y1']+t['y2'])/2)>abs(t['y2']-t['y1'])/2+p['h']/2+30: continue
            if X.seg_pad_dist(pt,t['x1'],t['y1'],t['x2'],t['y2'],t['w'])<=0: uf.union(('pad',i),('trk',j))
        # pad-via
        for k,v in enumerate(vias):
            if X.pad_dist(pt,v['x'],v['y'])<=v['r']: uf.union(('pad',i),('via',k))
        # pad-fill
        for ei,(n,l,r,bb) in enumerate(ents):
            if p['lay'] not in (0,l): continue
            pts=[(p['x'],p['y']),(p['x']-p['w']/2+2,p['y']-p['h']/2+2),(p['x']+p['w']/2-2,p['y']-p['h']/2+2),(p['x']-p['w']/2+2,p['y']+p['h']/2-2),(p['x']+p['w']/2-2,p['y']+p['h']/2-2)]
            if any(FIL.inside([(n,l,r,bb)],n,l,x,y) for x,y in pts): uf.union(('pad',i),('fil',ei))
    for j,t in enumerate(tracks):
        for k,v in enumerate(vias):
            if X.seg_pt(t['x1'],t['y1'],t['x2'],t['y2'],v['x'],v['y'])<=t['w']/2+v['r']: uf.union(('trk',j),('via',k))
        for ei,(n,l,r,bb) in enumerate(ents):
            if l!=t['lay']: continue
            L=math.hypot(t['x2']-t['x1'],t['y2']-t['y1']); nn=max(2,int(L/5)+1)
            hit=False
            for s in range(nn):
                f=s/(nn-1); x=t['x1']+(t['x2']-t['x1'])*f; y=t['y1']+(t['y2']-t['y1'])*f
                if FIL.inside([(n,l,r,bb)],n,l,x,y): hit=True; break
            if hit: uf.union(('trk',j),('fil',ei))
        for j2 in range(j+1,len(tracks)):
            t2=tracks[j2]
            if t2['lay']!=t['lay']: continue
            if max(t['x1'],t['x2'])<min(t2['x1'],t2['x2'])-20 or min(t['x1'],t['x2'])>max(t2['x1'],t2['x2'])+20: continue
            if max(t['y1'],t['y2'])<min(t2['y1'],t2['y2'])-20 or min(t['y1'],t['y2'])>max(t2['y1'],t2['y2'])+20: continue
            if X.seg_seg((t['x1'],t['y1'],t['x2'],t['y2']),(t2['x1'],t2['y1'],t2['x2'],t2['y2']))<=(t['w']+t2['w'])/2: uf.union(('trk',j),('trk',j2))
    for a in range(len(vias)):
        for b in range(a+1,len(vias)):
            if math.hypot(vias[a]['x']-vias[b]['x'],vias[a]['y']-vias[b]['y'])<=vias[a]['r']+vias[b]['r']: uf.union(('via',a),('via',b))
        for ei,(n,l,r,bb) in enumerate(ents):
            if FIL.inside([(n,l,r,bb)],n,l,vias[a]['x'],vias[a]['y']): uf.union(('via',a),('fil',ei))
    comps=defaultdict(list)
    for i,p in enumerate(pads): comps[uf.find(('pad',i))].append(('pad',i))
    for j,t in enumerate(tracks): comps[uf.find(('trk',j))].append(('trk',j))
    for k,v in enumerate(vias): comps[uf.find(('via',k))].append(('via',k))
    for ei in range(len(ents)): comps[uf.find(('fil',ei))].append(('fil',ei))
    islands=[]
    for root,mem in comps.items():
        objs=[]
        for kind,idx in mem:
            if kind=='pad': p=pads[idx]; objs.append({'kind':'pad','id':p['id'],'label':p['des']+'.'+p['num'],'x':p['x'],'y':p['y'],'lay':p['lay']})
            elif kind=='trk': t=tracks[idx]; objs.append({'kind':'trk','id':t['id'],'label':'L%d(%.0f,%.0f)->(%.0f,%.0f)'%(t['lay'],t['x1'],t['y1'],t['x2'],t['y2']),'x':(t['x1']+t['x2'])/2,'y':(t['y1']+t['y2'])/2,'lay':t['lay']})
            elif kind=='via': v=vias[idx]; objs.append({'kind':'via','id':v['id'],'label':'(%.0f,%.0f)'%(v['x'],v['y']),'x':v['x'],'y':v['y'],'lay':0})
            else: objs.append({'kind':'fil','id':'','label':'fill%d L%d'%(ents[idx][0],ents[idx][1]),'x':0,'y':0,'lay':ents[idx][1]})
        islands.append({'root':str(root),'n_obj':len(objs),'objs':objs})
    islands.sort(key=lambda d:-d['n_obj'])
    return islands

rec=json.load(open('.work_route_20261205/bridge/B01_SUPERVISOR_r2_apply.json'))
reported=set()
for v in rec.get('violations') or []:
    if v.get('rule')=='Connection Error':
        for o in (v.get('objs') or []): reported.add(str(o))
print('native reported objs:',len(reported))
out={}
for net in ('+VLED','+5V','GND'):
    isl=build_net(net)
    out[net]=isl
    print('=== %s: %d islands, main n=%d'%(net,len(isl),isl[0]['n_obj'] if isl else 0))
    main_ids={o['id'] for o in isl[0]['objs']} if isl else set()
    bad=[i for i in reported if i in main_ids]
    print('  main contains reported:',len(bad))
    covered=set()
    for idx,ii in enumerate(isl):
        reps=[o for o in ii['objs'] if o['id'] in reported]
        covered.update(o['id'] for o in reps)
        tag='MAIN' if idx==0 else 'isl%d'%idx
        print('  %s n=%d reported=%d'%(tag,ii['n_obj'],len(reps)))
        if idx>0:
            for o in ii['objs']:
                mark='*' if o['id'] in reported else ' '
                print('    %s %-4s %-28s L%s (%.0f,%.0f)'%(mark,o['kind'],o['label'][:28],o['lay'],o['x'],o['y']))
    print('  reported covered:',len(covered & reported),'/',len([r for r in reported]))
json.dump(out,open('.work_route_20261205/bridge/B01_SUPERVISOR_r3_islands.json','w'),ensure_ascii=False,indent=1)
print('saved islands')
