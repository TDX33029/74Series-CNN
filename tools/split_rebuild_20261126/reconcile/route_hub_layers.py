#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-1：剩余 22 网用「TH 焊盘当层间桥」布：R->TH 走底层，TH->TH 走内层1，实现零过孔。"""
import json, math, sys, urllib.request
import numpy as np
from pathlib import Path
from collections import defaultdict

sys.path.insert(0, str(Path(__file__).resolve().parent))
from b1_grid_route import (STEP, NX, NY, pad_allow_indices, astar, simplify,
                          mst_edges, raster_line, raster_pad)

ROOT = Path(r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126')
DUMP = ROOT / '.work/auth/b1_dump_after_lines.json'
SNAP = ROOT / '.work/auth/b1_lines_snapshot.json'
OUT = ROOT / '.work/auth/b1_hub_plan.json'
URL = 'http://127.0.0.1:49620/execute'
L_BOT, L_IN = 2, 15
PAD_INFLATE = 11.0
TRACK_INFLATE = 14.0
TARGET = {'C1_ACC17','C1_ACC18','C1_ACC19','C1_ACC20','C1_ACC21','C1_ACC22','C1_ACC23','C1_ACC24','C1_ACC31','C1_RQ_HIGH','C1_RQ_HIGH_L0_0','C1_RQ_HIGH_L0_1','C1_RQ_HIGH_L0_2','C1_RQ_HIGH_L0_3','C1_RQ_NEG_N','C1_SAT_FLAG','C1_ACC29','C1_ACC30','C1_BM16','C1_PSUM_C3','C1_S34_C2','C1_SUM27'}

d = json.loads(DUMP.read_text(encoding='utf-8'))
snap = json.loads(SNAP.read_text(encoding='utf-8'))
pads_by_net = defaultdict(list)
allpads = []
for c in d['components']:
    for p in c['pads']:
        p = dict(p); p['ref'] = c['designator']; p['pad'] = p.get('padNumber')
        allpads.append(p)
        if p.get('net'):
            pads_by_net[p['net'].split('/')[-1]].append(p)

pad_block = {}; track_block = {}
for L in (L_BOT, L_IN):
    pb = np.zeros((NY, NX), dtype=bool)
    tb = np.zeros((NY, NX), dtype=bool)
    for p in allpads:
        if p.get('layer') == 12 or (L == L_BOT and p.get('layer') == 2):
            raster_pad({L: pb}, p, [L], PAD_INFLATE)
    pb[0:3,:]=True; pb[-3:,:]=True; pb[:,0:3]=True; pb[:,-3:]=True
    for l in snap:
        if l['layer'] == L:
            raster_line({L: tb}, L, l['sx'],l['sy'],l['ex'],l['ey'],TRACK_INFLATE)
    pad_block[L]=pb; track_block[L]=tb

def route(L, A, B):
    allow = set(pad_allow_indices(A, PAD_INFLATE)) | set(pad_allow_indices(B, PAD_INFLATE))
    sa=(int(round(A['x']/STEP)), int(round(A['y']/STEP)))
    sb=(int(round(B['x']/STEP)), int(round(B['y']/STEP)))
    path=astar(L,sa,sb,pad_block,{L:track_block[L]},allow)
    if not path:return None
    path=simplify(path,L,lambda ix,iy: bool(pad_block[L][iy,ix] or track_block[L][iy,ix]),allow)
    pts=[(A['x'],A['y'])]+[(ix*STEP,iy*STEP) for ix,iy in path]+[(B['x'],B['y'])]
    clean=[pts[0]]
    for q in pts[1:]:
        if math.hypot(q[0]-clean[-1][0],q[1]-clean[-1][1])<1e-6:continue
        clean.append(q)
    return clean

def add(clean,L,track_block):
    segs=[]
    for k in range(len(clean)-1):
        x1,y1=clean[k];x2,y2=clean[k+1]
        if math.hypot(x1-x2,y1-y2)<1e-6:continue
        segs.append({'x1':round(x1,3),'y1':round(y1,3),'x2':round(x2,3),'y2':round(y2,3)})
        raster_line({L:track_block[L]},L,x1,y1,x2,y2,TRACK_INFLATE)
    return segs

plan=[]
for net in sorted(TARGET):
    pins=pads_by_net.get(net,[])
    if len(pins)<2: print('SKIP',net);continue
    smd=[p for p in pins if p.get('layer')==2]
    th=[p for p in pins if p.get('layer')==12]
    segs=[]
    ok=True
    if smd:
        A=smd[0]
        # 从 R 底层走到某个 TH 焊盘，选最短
        best=None
        for B in th:
            path=route(L_BOT,A,B)
            if path:
                cost=sum(math.hypot(path[k+1][0]-path[k][0],path[k+1][1]-path[k][1]) for k in range(len(path)-1))
                if best is None or cost<best[0]: best=(cost,B,path)
        if not best:
            print('FAIL bottom',net); ok=False
        else:
            B,path=best[1],best[2]
            segs+= [dict(s, layer=L_BOT) for s in add(path,L_BOT,track_block)]
            hub=B
            # hub 起来的所有 TH 焊盘走内层1
            for C in th:
                if C is hub: continue
                path=route(L_IN,hub,C)
                if not path:
                    print('FAIL inner',net,hub['ref'],'->',C['ref']);ok=False;break
                segs += [dict(s, layer=L_IN) for s in add(path,L_IN,track_block)]
    else:
        hub=th[0]
        for C in th[1:]:
            path=route(L_IN,hub,C)
            if not path:
                print('FAIL inner',net,hub['ref'],'->',C['ref']);ok=False;break
            segs += [dict(s, layer=L_IN) for s in add(path,L_IN,track_block)]
    if not ok: print('FAIL',net);continue
    plan.append({'net':net,'lines':segs})
    print('OK',net,'segs',len(segs))

json.dump(plan,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)
print('nets',len(plan),'segs',sum(len(x['lines']) for x in plan))

def post(code):
    req=urllib.request.Request(URL,data=json.dumps({'code':code}).encode('utf-8'),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=240) as r:return json.loads(r.read().decode('utf-8'))
lines=[dict(s,net=e['net']) for e in plan for s in e['lines']]
created=0
for i in range(0,len(lines),40):
    code=("const items=%s;let ok=0,err=0;for(const it of items){try{const o=await eda.pcb_PrimitiveLine.create(it.net,it.layer,it.x1,it.y1,it.x2,it.y2,6);if(o)ok++;else err++;}catch(e){err++;}}return JSON.stringify({ok:ok,err:err});")%json.dumps(lines[i:i+40])
    r=json.loads(post(code)['result']);created+=r.get('ok',0);print('chunk',i,r)
print('created',created)
print(post("const s=await eda.pcb_Document.save();return JSON.stringify({save:s});"))
