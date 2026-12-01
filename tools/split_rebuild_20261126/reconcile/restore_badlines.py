#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""恢复 17 个坏网在 b1_dump_after_lines.json 的原始走线：按当前实测 ID 精确删，再重建旧线。"""
import json, urllib.request
from pathlib import Path

ROOT = Path(r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126')
OLD = ROOT / '.work/auth/b1_dump_after_lines.json'
NOW = ROOT / '.work/auth/b1_badlines_now.json'
URL = 'http://127.0.0.1:49620/execute'


def post(code):
    req = urllib.request.Request(URL, data=json.dumps({'code': code}).encode('utf-8'),
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=200) as r:
        return json.loads(r.read().decode('utf-8'))


d = json.loads(OLD.read_text(encoding='utf-8'))
old = [l for l in d['copper']['lines'] if l['net']]
badnets = {'AUTO_2N2566','AUTO_2N2693_F4AD71','AUTO_2N2713','AUTO_2N2715','AUTO_3N9527','AUTO_3N9534','AUTO_3N9541','AUTO_3N9548','AUTO_3N9562','AUTO_3N9569','AUTO_3N9576','AUTO_3N9583','AUTO_3N9739','AUTO_3N9746','AUTO_3N9753','AUTO_3N9760','AUTO_3N9767'}
old = [l for l in old if l['net'].split('/')[-1] in badnets]
print('old', len(old))

now = json.loads(NOW.read_text(encoding='utf-8'))
print('now', len(now), 'nets', sorted({x['net'].split('/')[-1] for x in now}))
res = post("const nets=%s;const out=[];const ids=await eda.pcb_PrimitiveLine.getAllPrimitiveId();for(const id of ids){const o=await eda.pcb_PrimitiveLine.get(id);if(o&&nets.includes(o.net.split('/').pop()))out.push(id);}let ok=0;for(const id of out){if(await eda.pcb_PrimitiveLine.delete(id))ok++;}return JSON.stringify({found:out.length,deleted:ok});" % json.dumps(sorted(badnets)))
print(res['result'])

created = 0
for i in range(0, len(old), 40):
    chunk = old[i:i + 40]
    code = ("const items=%s;let ok=0,err=0;for(const it of items){try{const o=await eda.pcb_PrimitiveLine.create(it.net,it.layer,it.startX,it.startY,it.endX,it.endY,it.lineWidth||6);if(o)ok++;else err++;}catch(e){err++;}}return JSON.stringify({ok:ok,err:err});") % json.dumps(chunk)
    r = json.loads(post(code)['result'])
    created += r.get('ok', 0)
    print(r)
print('created', created)
print(post("const s=await eda.pcb_Document.save();return JSON.stringify({save:s});"))
