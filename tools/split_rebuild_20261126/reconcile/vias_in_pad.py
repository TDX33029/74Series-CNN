#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 16 个 via 直接放在 R 焊盘中心（via-in-pad），消除右侧 45° 斜线束。"""
import json, urllib.request
from pathlib import Path

ROOT = Path(r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126')
PLAN = ROOT / '.work/auth/b1_grid_plan_v7.json'
DUMP = ROOT / '.work/auth/b1_dump_after_lines.json'
OUT = ROOT / '.work/auth/b1_grid_plan_v11_viainpad.json'
URL = 'http://127.0.0.1:49620/execute'
LID = [1, 2, 15, 16, 17, 18]
TARGET = {'C1_ACC17','C1_ACC18','C1_ACC19','C1_ACC20','C1_ACC21','C1_ACC22','C1_ACC23','C1_ACC24','C1_ACC31','C1_RQ_HIGH','C1_RQ_HIGH_L0_0','C1_RQ_HIGH_L0_1','C1_RQ_HIGH_L0_2','C1_RQ_HIGH_L0_3','C1_RQ_NEG_N','C1_SAT_FLAG'}

def post(code):
    req=urllib.request.Request(URL,data=json.dumps({'code':code}).encode('utf-8'),headers={'Content-Type':'application/json'})
    with urllib.request.urlopen(req,timeout=240) as r:return json.loads(r.read().decode('utf-8'))

d=json.loads(DUMP.read_text(encoding='utf-8'))
rpads={}
for c in d['components']:
    for p in c['pads']:
        if p.get('layer')==2 and p.get('net','').split('/')[-1] in TARGET and c['designator'].startswith('R'):
            rpads[p['net'].split('/')[-1]]=(p['x'],p['y'])

plan=json.loads(PLAN.read_text(encoding='utf-8'))
sel=[]
for e in plan:
    n=e['net'].split('/')[-1]
    if n not in TARGET:continue
    old=[tuple(v) for v in e.get('vias',[])]
    rp=rpads.get(n)
    if not old or not rp:print('skip',n);continue
    newv=[rp[0],rp[1]]
    lines=[]
    for s in e.get('lines',[]):
        p1=(s['X1'],s['Y1']);p2=(s['X2'],s['Y2'])
        if p1 in old and p2==(rp[0],rp[1]):continue
        if p2 in old and p1==(rp[0],rp[1]):continue
        if p1 in old:s['X1'],s['Y1']=newv
        if p2 in old:s['X2'],s['Y2']=newv
        lines.append(s)
    e['lines']=lines;e['vias']=[newv];sel.append(e)
print('nets',len(sel),'lines',sum(len(e['lines']) for e in sel))
json.dump(sel,open(OUT,'w',encoding='utf-8'),ensure_ascii=False,indent=1)

print(post("const nets=%s;const out=[];const ids=await eda.pcb_PrimitiveLine.getAllPrimitiveId();for(const id of ids){const o=await eda.pcb_PrimitiveLine.get(id);if(o&&nets.includes(o.net.split('/').pop()))out.push(id);}let ok=0;for(const id of out){if(await eda.pcb_PrimitiveLine.delete(id))ok++;}return JSON.stringify({found:out.length,deleted:ok});" % json.dumps(sorted(TARGET))))
print(post("const nets=%s;const out=[];const ids=await eda.pcb_PrimitiveVia.getAllPrimitiveId();for(const id of ids){const o=await eda.pcb_PrimitiveVia.get(id);if(o&&nets.includes(o.net.split('/').pop()))out.push(id);}let ok=0;for(const id of out){if(await eda.pcb_PrimitiveVia.delete(id))ok++;}return JSON.stringify({found:out.length,deleted:ok});" % json.dumps(sorted(TARGET))))
lines,vias=[],[]
for e in sel:
    for s in e['lines']:lines.append({'net':e['net'],'layer':LID[s['Layer']],'x1':s['X1'],'y1':s['Y1'],'x2':s['X2'],'y2':s['Y2']})
    for v in e['vias']:vias.append({'net':e['net'],'x':v[0],'y':v[1]})
for i in range(0,len(lines),40):
    code=("const items=%s;let ok=0,err=0;for(const it of items){try{const o=await eda.pcb_PrimitiveLine.create(it.net,it.layer,it.x1,it.y1,it.x2,it.y2,6);if(o)ok++;else err++;}catch(e){err++;}}return JSON.stringify({ok:ok,err:err});")%json.dumps(lines[i:i+40])
    print(json.loads(post(code)['result']))
vt=0
for v in vias:
    r=post("try{const o=await eda.pcb_PrimitiveVia.create(%s,%s,%s,12,20);return JSON.stringify({ok:!!o});}catch(e){return JSON.stringify({err:String(e)});}"%(json.dumps(v['net']),v['x'],v['y']))
    res=json.loads(r['result'])
    if res.get('ok'):vt+=1
    else:print('ERR',v,res)
print('vias',vt)
print(post("const s=await eda.pcb_Document.save();return JSON.stringify({save:s});"))
