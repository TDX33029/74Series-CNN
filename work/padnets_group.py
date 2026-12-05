#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按组改 PCB 连接器焊盘的网（只改 net，不动位置/层/器件）。

定位方式：现场读所有焊盘 (layer,x,y) ↔ 审计表 work/<组>_conn_live.json 的焊盘坐标，
命中后按 connmap 目标写 net。绝不用 bbox / 引脚号猜（K45/K73）。

流程：改 → pcb save → doc reload → 现场回读逐焊盘比目标（不一致必须 0）。

usage: padnets_group.py B06A_CONV2 [--boards 1,2] [--dry]
"""
import argparse
import json
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groups as G

ALL_PADS = r"""
const pads = await eda.pcb_PrimitivePad.getAll();
return pads.map(p=>({id:p.getState_PrimitiveId(), pin:String(p.getState_PadNumber()),
                     net:p.getState_Net()||'', layer:p.getState_Layer(),
                     x:Math.round(p.getState_X()*100)/100,
                     y:Math.round(p.getState_Y()*100)/100}));
"""

SET = r"""
const items = __ITEMS__;
let ok = 0, bad = [];
for (const it of items) {
  try {
    const p = await eda.pcb_PrimitivePad.get(it.id);
    if(!p) { bad.push([it.id,'nf']); continue; }
    const a = p.toAsync(); a.setState_Net(it.net); await a.done(); ok++;
  } catch(e) { bad.push([it.id, String(e).slice(0,60)]); }
}
return {ok: ok, bad: bad};
"""


def ex(proj, doc, code, timeout=600):
    rc, txt = G.call(proj, ['debug', 'exec', '--doc', doc, '--timeout', '600',
                            '--code', code], timeout + 120)
    d = G.jl(txt) or {}
    val = (d.get('result') or d or {})
    if isinstance(val, dict) and 'value' in val:
        val = val['value']
    if not isinstance(val, (list, dict)):
        raise RuntimeError('debug exec 返回异常: ' + txt.strip()[-200:])
    return val


def tables(group, no):
    live = json.load(open('work/%s_conn_live.json' % group, encoding='utf-8'))[str(no)]
    cm = G.load_connmap(group, no)
    coord, tmap = {}, {}
    for d, r in live.items():
        pins = (cm.get('f1') if int(r['layer']) == 1 else cm.get('f2')) or {}
        m = pins.get(d)
        if m is None:
            continue
        tmap[d] = m
        for p in r['pads']:
            coord[(int(r['layer']), round(float(p['x']), 2), round(float(p['y']), 2))] = \
                (d, str(p['padNumber']))
    return coord, tmap


def diff_of(pads, coord, tmap):
    changes, hit, per = [], {}, {}
    for p in pads:
        key = (p['layer'], round(float(p['x']), 2), round(float(p['y']), 2))
        if key not in coord:
            continue
        d, pin = coord[key]
        hit[d] = hit.get(d, 0) + 1
        want = tmap.get(d, {}).get(pin, '')
        if (p['net'] or '') != want:
            changes.append({'id': p['id'], 'net': want, 'd': d, 'pin': pin,
                            'was': p['net'], 'x': p['x'], 'y': p['y']})
            per[d] = per.get(d, 0) + 1
    return changes, hit, per


def one(proj, group, no, doc, dry):
    coord, tmap = tables(group, no)
    pads = ex(proj, doc, ALL_PADS)
    changes, hit, per = diff_of(pads, coord, tmap)
    G.log('板%d: 焊盘总数 %d，连接器命中 %s，需改 %d %s'
          % (no, len(pads), hit, len(changes), per))
    miss = [d for d in tmap if not hit.get(d)]
    if miss:
        G.log('!! 板%d 这些连接器一个焊盘都没命中: %s' % (no, miss))
    if dry or not changes:
        return len(changes), 0
    ok = 0
    for i in range(0, len(changes), 30):
        chunk = [{'id': c['id'], 'net': c['net']} for c in changes[i:i + 30]]
        r = ex(proj, doc, SET.replace('__ITEMS__', json.dumps(chunk, ensure_ascii=False)))
        ok += r.get('ok', 0)
        if r.get('bad'):
            G.log('   失败 %d: %s' % (len(r['bad']), r['bad'][:3]))
        G.log('   板%d %d/%d' % (no, ok, len(changes)))
    G.call(proj, ['pcb', 'save', '--doc', doc], 1800)
    G.call(proj, ['doc', 'reload', '--doc', doc], 1800)
    pads = ex(proj, doc, ALL_PADS)
    left, hit2, per2 = diff_of(pads, coord, tmap)
    G.log('板%d: reload 后复核 剩余不一致 %d %s' % (no, len(left), per2))
    for c in left[:6]:
        G.log('   (%s %s,%s) %s 仍为 %r 目标 %r'
              % (c['d'], c['x'], c['y'], c['pin'], c['was'], c['net']))
    return len(changes), len(left)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('group')
    ap.add_argument('--boards', default='')
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    proj = G.proj_of(a.group)
    ds = G.docs(a.group)
    want = [int(x) for x in a.boards.split(',')] if a.boards else sorted(ds)
    G.log('== %s proj=%s dry=%s 板=%s' % (a.group, proj, a.dry, want))
    tot, bad = 0, 0
    with G.lock('padnets-' + a.group):
        G.ensure_project(proj)
        for no in want:
            if not ds.get(no):
                continue
            n, b = one(proj, a.group, no, ds[no]['pcb'], a.dry)
            tot += n
            bad += b
    G.log('== 合计需改 %d，reload 后剩余不一致 %d' % (tot, bad))
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    raise SystemExit(main())
