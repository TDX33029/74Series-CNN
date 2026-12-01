#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""删除 DRC 报出的所有 TearDrop 区域对象，只删冲突泪滴，不动走线。"""
import json, urllib.request

URL = 'http://127.0.0.1:49620/execute'


def post(code):
    req = urllib.request.Request(URL, data=json.dumps({'code': code}).encode('utf-8'),
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=200) as r:
        return json.loads(r.read().decode('utf-8'))


r = post("const r=await eda.pcb_Drc.check(true,false,true); return JSON.stringify(r);")
obj = json.loads(r['result'])
ids = set()
for cat in obj:
    if 'Clearance' not in str(cat.get('name', '')):
        continue
    for sub in cat.get('list', []):
        for it in sub.get('list', []):
            for k in ('obj1', 'obj2'):
                o = it.get(k) or {}
                if str(o.get('typeName', '')).lower() == 'teardrop':
                    oid = ((it.get('explanation', {}) or {}).get('errData', {}) or {}).get(k)
                    if oid:
                        ids.add(oid)
print('teardrop ids', len(ids))
if ids:
    code = ("const ids=%s; let ok=0,fail=0;"
            "for(const id of ids){try{const d=await eda.pcb_PrimitiveRegion.delete(id); if(d)ok++;else fail++;}catch(e){fail++;}}"
            "const s=await eda.pcb_Document.save();"
            "return JSON.stringify({ok:ok,fail:fail,save:s});") % json.dumps(sorted(ids))
    print(post(code))
