#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""通过官方桥直接写布线计划（分块，避免 CLI 逐段耗时）。"""
import json, sys, urllib.request
from pathlib import Path

PLAN = Path(r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126\.work\auth\b1_grid_plan_v7.json')
URL = 'http://127.0.0.1:49620/execute'
LID = [1, 2, 15, 16, 17, 18]


def post(code):
    body = json.dumps({'code': code}).encode('utf-8')
    req = urllib.request.Request(URL, data=body, headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=200) as r:
        return json.loads(r.read().decode('utf-8'))


def main():
    plan = json.loads(PLAN.read_text(encoding='utf-8'))
    lines = []
    vias = []
    for e in plan:
        net = e['net']
        for s in e.get('lines', []):
            lines.append({'net': net, 'layer': LID[s['Layer']], 'x1': s['X1'], 'y1': s['Y1'],
                          'x2': s['X2'], 'y2': s['Y2']})
        for v in e.get('vias', []):
            vias.append({'net': net, 'x': v[0], 'y': v[1]})
    print('lines', len(lines), 'vias', len(vias))
    total = 0
    for i in range(0, len(lines), 80):
        chunk = lines[i:i + 80]
        code = ("const items=%s; let ok=0,err=[];"
                "for(const it of items){try{const o=await eda.pcb_PrimitiveLine.create(it.net,it.layer,it.x1,it.y1,it.x2,it.y2,6);"
                "if(o)ok++;else err.push(it);}catch(e){err.push({it:String(e)});}}"
                "return JSON.stringify({ok:ok,err:err.length,first:err[0]||null});") % json.dumps(chunk)
        r = post(code)
        if not r.get('success'):
            print('BRIDGE FAIL', r); break
        res = json.loads(r['result'])
        total += res.get('ok', 0)
        print('chunk', i, 'ok', res.get('ok'), 'err', res.get('err'), res.get('first'))
        if res.get('err'):
            break
    print('created lines', total)
    vt = 0
    for v in vias:
        code = ("try{const o=await eda.pcb_PrimitiveVia.create(%s,%s,%s,12,24);return JSON.stringify({ok:!!o});}"
                "catch(e){return JSON.stringify({err:String(e)});}") % (
            json.dumps(v['net']), v['x'], v['y'])
        r = post(code)
        if not r.get('success'):
            print('VIA BRIDGE FAIL', r); break
        res = json.loads(r['result'])
        if res.get('ok'):
            vt += 1
        else:
            print('VIA ERR', v, res)
    print('created vias', vt)
    r = post("const s=await eda.pcb_Document.save(); const n=(await eda.pcb_PrimitiveLine.getAllPrimitiveId()||[]).length;"
             "const v=(await eda.pcb_PrimitiveVia.getAllPrimitiveId()||[]).length; return JSON.stringify({saved:s,lines:n,vias:v});")
    print('save', r)


if __name__ == '__main__':
    main()
