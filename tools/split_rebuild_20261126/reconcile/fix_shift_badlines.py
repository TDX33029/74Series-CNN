#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 17 条贴边水平线沿远离被压焊盘方向平移 2~3 mil，邻接折点同步。"""
import json, urllib.request
from pathlib import Path

ROOT = Path(r'D:\Document\tempPrj\74Series-CNN\tools\split_rebuild_20261126')
OLD = ROOT / '.work/auth/b1_dump_after_lines.json'
URL = 'http://127.0.0.1:49620/execute'
BAD = set('AUTO_2N2566 AUTO_2N2693_F4AD71 AUTO_2N2713 AUTO_2N2715 AUTO_3N9527 AUTO_3N9534 AUTO_3N9541 AUTO_3N9548 AUTO_3N9562 AUTO_3N9569 AUTO_3N9576 AUTO_3N9583 AUTO_3N9739 AUTO_3N9746 AUTO_3N9753 AUTO_3N9760 AUTO_3N9767'.split())

# 被压焊盘：net -> (designator, padNumber)
VICTIM = {
 'AUTO_2N2715': ('Q64', '2'),
 'AUTO_3N9569': ('Q53', '2'),
 'AUTO_3N9562': ('Q54', '2'),
 'AUTO_3N9576': ('Q55', '2'),
 'AUTO_3N9583': ('Q56', '2'),
 'AUTO_3N9746': ('Q58', '2'),
 'AUTO_3N9739': ('Q57', '3'),
 'AUTO_3N9527': ('Q49', '2'),
 'AUTO_3N9534': ('Q50', '2'),
 'AUTO_3N9541': ('Q51', '2'),
 'AUTO_3N9548': ('Q52', '2'),
 'AUTO_3N9753': ('Q59', '2'),
 'AUTO_3N9760': ('Q60', '2'),
 'AUTO_3N9767': ('Q61', '2'),
 'AUTO_2N2693_F4AD71': ('Q69', '3'),
 'AUTO_2N2566': ('Q68', '2'),
 'AUTO_2N2713': ('Q64', '1'),
}


def post(code):
    req = urllib.request.Request(URL, data=json.dumps({'code': code}).encode('utf-8'),
                                 headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=240) as r:
        return json.loads(r.read().decode('utf-8'))


d = json.loads(OLD.read_text(encoding='utf-8'))
old = [l for l in d['copper']['lines'] if l['net'].split('/')[-1] in BAD]
pads = {}
for c in d['components']:
    for p in c['pads']:
        pads[(c['designator'], p['padNumber'])] = p
print('old lines', len(old))

changes = {}
NEED = 8.98  # 5.98 clearance + 3.0 half track
for net, (des, pn) in VICTIM.items():
    pad = pads[(des, pn)]
    px, py = pad['x'], pad['y']
    pw, ph = pad['width'] / 2, pad['height'] / 2
    cands = []
    for l in old:
        if l['net'].split('/')[-1] != net:
            continue
        y1, y2 = l['startY'], l['endY']
        x1, x2 = l['startX'], l['endX']
        if y1 != y2:
            continue
        y = y1
        xmin, xmax = min(x1, x2), max(x1, x2)
        if xmax < px - pw - 10 or xmin > px + pw + 10:
            continue
        if y < py - ph:
            gap = (py - ph) - y
            delta = -max(2.0, NEED - gap + 0.2)
        elif y > py + ph:
            gap = y - (py + ph)
            delta = max(2.0, NEED - gap + 0.2)
        else:
            continue
        if gap < NEED:
            cands.append((gap, l, delta))
    if not cands:
        print('NO CAND', net)
        continue
    gap, l, delta = min(cands, key=lambda z: z[0])
    delta = round(delta, 1)
    y = l['startY']
    x1, x2 = l['startX'], l['endX']
    # 相邻折点若端点正好在这条水平线两端，也要跟着移动
    changes[l['primitiveId']] = delta
    for m in old:
        if m is l or m['net'].split('/')[-1] != net:
            continue
        if m['startY'] == y and m['endY'] == y:
            continue
        if m['startY'] == y and m['startX'] in (x1, x2):
            changes[m['primitiveId']] = ('sy', delta)
        if m['endY'] == y and m['endX'] in (x1, x2):
            changes[m['primitiveId']] = ('ey', delta)
    print('net', net, 'line', l['primitiveId'], (x1, y, x2, y), 'pad', des, pn, 'gap', round(gap, 2), 'delta', delta)

new = []
for l in old:
    ch = changes.get(l['primitiveId'])
    l2 = dict(l)
    if isinstance(ch, float):
        l2['startY'] += ch
        l2['endY'] += ch
    elif isinstance(ch, tuple):
        if ch[0] == 'sy':
            l2['startY'] += ch[1]
        else:
            l2['endY'] += ch[1]
    new.append(l2)
print('changed', len(changes), 'of', len(new))

# 读取当前板上坏网全部线并精确删除
code = "const nets=%s;const out=[];const ids=await eda.pcb_PrimitiveLine.getAllPrimitiveId();for(const id of ids){const o=await eda.pcb_PrimitiveLine.get(id);if(o&&nets.includes(o.net.split('/').pop()))out.push(id);}let ok=0;for(const id of out){if(await eda.pcb_PrimitiveLine.delete(id))ok++;}return JSON.stringify({found:out.length,deleted:ok});" % json.dumps(sorted(BAD))
print(post(code))

created = 0
for i in range(0, len(new), 40):
    chunk = new[i:i + 40]
    code = ("const items=%s;let ok=0,err=0;for(const it of items){try{const o=await eda.pcb_PrimitiveLine.create(it.net,it.layer,it.startX,it.startY,it.endX,it.endY,it.lineWidth||6);if(o)ok++;else err++;}catch(e){err++;}}return JSON.stringify({ok:ok,err:err});") % json.dumps(chunk)
    r = json.loads(post(code)['result'])
    created += r.get('ok', 0)
    print(r)
print('created', created)
print(post("const s=await eda.pcb_Document.save();return JSON.stringify({save:s});"))
