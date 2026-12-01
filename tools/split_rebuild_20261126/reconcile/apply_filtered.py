#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""写入 B1 计划中不含过孔的网络，用于隔离 DRC 泪滴/过孔问题。"""
import json, urllib.request
from pathlib import Path

PLAN = Path(r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth\b1_grid_plan_v7.json')
URL = 'http://127.0.0.1:49620/execute'
LID = [1, 2, 15, 16, 17, 18]


def post(code):
    req = urllib.request.Request(URL, data=json.dumps({'code': code}).encode('utf-8'),
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=200) as r:
        return json.loads(r.read().decode('utf-8'))


plan = json.loads(PLAN.read_text(encoding='utf-8'))
lines = []
skipped = []
for e in plan:
    if e.get('vias'):
        skipped.append(e['net'])
        continue
    for s in e.get('lines', []):
        lines.append({'net': e['net'], 'layer': LID[s['Layer']], 'x1': s['X1'], 'y1': s['Y1'],
                      'x2': s['X2'], 'y2': s['Y2']})
print('lines', len(lines), 'skip nets', len(skipped))
total = 0
for i in range(0, len(lines), 80):
    chunk = lines[i:i + 80]
    code = ("const items=%s; let ok=0,err=[];"
            "for(const it of items){try{const o=await eda.pcb_PrimitiveLine.create(it.net,it.layer,it.x1,it.y1,it.x2,it.y2,6);"
            "if(o)ok++;else err.push(it);}catch(e){err.push({it:String(e)});}}"
            "return JSON.stringify({ok:ok,err:err.length,first:err[0]||null});") % json.dumps(chunk)
    r = post(code)
    res = json.loads(r['result'])
    total += res.get('ok', 0)
    print('chunk', i, res.get('ok'), res.get('err'), res.get('first'))
    if res.get('err'):
        break
print('created', total)
r = post("const s=await eda.pcb_Document.save(); const n=(await eda.pcb_PrimitiveLine.getAllPrimitiveId()||[]).length;"
         "const v=(await eda.pcb_PrimitiveVia.getAllPrimitiveId()||[]).length; return JSON.stringify({saved:s,lines:n,vias:v});")
print('save', r)
