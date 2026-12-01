#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""为 17 个 Q-R SMD 网做 4 段狗腿，绕开 Q 中点 GND 焊盘。"""
import json, urllib.request, re
from pathlib import Path

ROOT = Path(r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126')
DUMP = ROOT / '.work/auth/b1_dump_after_lines.json'
DRC = ROOT / '.work/auth/b1_drc_raw.json'
URL = 'http://127.0.0.1:49620/execute'


def post(code):
    req = urllib.request.Request(URL, data=json.dumps({'code': code}).encode('utf-8'),
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=200) as r:
        return json.loads(r.read().decode('utf-8'))


d = json.loads(DUMP.read_text(encoding='utf-8'))
drc = json.loads(DRC.read_text(encoding='utf-8'))
bad = set()
for cat in drc:
    if 'Clearance' not in str(cat.get('name', '')):
        continue
    for sub in cat.get('list', []):
        if 'SMD Pad to Track' not in str(sub.get('name', '')):
            continue
        for it in sub.get('list', []):
            s = it['obj1']['suffix']
            m = re.search(r'\((.+?)\):', s)
            if m:
                bad.add(m.group(1).split('/')[-1])
print('bad nets', len(bad), sorted(bad))

pads = {}
for c in d['components']:
    for p in c['pads']:
        if p['net'] in bad:
            pads.setdefault(p['net'], []).append((c['designator'], p))

# 删除坏网现有全部走线
lines = [l for l in d['copper']['lines'] if l['net'] in bad or l['net'].split('/')[-1] in bad]
print('old lines', len(lines))
if lines:
    ids = [l['primitiveId'] for l in lines]
    print(post("const ids=%s;let ok=0;for(const id of ids){if(await eda.pcb_PrimitiveLine.delete(id))ok++;}return ok;" % json.dumps(ids)))

new = []
for net in sorted(bad):
    ps = pads.get(net, [])
    # 找到 Q 的 pin1 和 R 的 pin1（2 脚网）
    q = next(((des, p) for des, p in ps if des.startswith('Q')), None)
    r = next(((des, p) for des, p in ps if des.startswith('R')), None)
    if not q or not r:
        print('SKIP', net, ps)
        continue
    qx, qy = q[1]['x'], q[1]['y']
    rx, ry = r[1]['x'], r[1]['y']
    lane_y = qy - 120 if qy >= 300 else qy + 120
    lane_x = 3310.0
    pts = [(qx, qy), (qx, lane_y), (lane_x, lane_y), (lane_x, ry), (rx, ry)]
    for a, b in zip(pts, pts[1:]):
        new.append({'net': net, 'layer': 2, 'x1': a[0], 'y1': a[1], 'x2': b[0], 'y2': b[1]})
print('new segments', len(new))
for n in sorted(bad):
    print(n, pads.get(n, [])[:2])

created = 0
for i in range(0, len(new), 60):
    chunk = new[i:i + 60]
    code = ("const items=%s;let ok=0,err=0;"
            "for(const it of items){try{const o=await eda.pcb_PrimitiveLine.create(it.net,it.layer,it.x1,it.y1,it.x2,it.y2,6);"
            "if(o)ok++;else err++;}catch(e){err++;}}return JSON.stringify({ok:ok,err:err});") % json.dumps(chunk)
    res = json.loads(post(code)['result'])
    created += res.get('ok', 0)
    print('chunk', i, res)
print('created', created)
print(post("const s=await eda.pcb_Document.save();return JSON.stringify({save:s});"))
