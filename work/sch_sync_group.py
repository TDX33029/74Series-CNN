#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按组把原理图连接器引脚网改成 connmap 目标（导线 net 直接改，不 disconnect）。

原理图里连接器每个脚挂一条短导线，脚的网络 = 那条导线的 net（K77）。
改网 = wire.toAsync().setState_Net(新网) + await done()，一块板几秒。
空网必须 `sch prim-delete --ids`（setState_Net('') 与删导线 API 都报 modify failed）。

所有调用带 --doc 钉页 + 看门狗（groups.call），不会把改动落到别的页上。

usage: sch_sync_group.py B06A_CONV2 [--boards 1,2] [--dry]
"""
import argparse
import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import groups as G

SCAN = r"""
const want = %s;
let has = {};
const pcs = await eda.sch_PrimitiveComponent.getAllPrimitiveId();
for (const id of (pcs||[])) {
  const c = await eda.sch_PrimitiveComponent.get(id);
  if(!c) continue;
  const d = String(c.getState_Designator() || '');
  if(!want[d]) continue;
  const pins = await c.getAllPins();
  has[d] = [];
  for (const p of pins) has[d].push({n:String(p.getState_PinNumber()),
      x:p.getState_X(), y:p.getState_Y(), rot:p.getState_Rotation()||0});
}
const wires = await eda.sch_PrimitiveWire.getAll();
const at = {};
for (const w of (wires||[])) {
  const L = w.getState_Line ? w.getState_Line() : null;
  if(!L || L.length < 4) continue;
  const id = w.getState_PrimitiveId(), net = w.getState_Net()||'';
  for (const xy of [[L[0],L[1]],[L[2],L[3]]]) {
    const k = xy[0]+','+xy[1];
    if(!at[k]) at[k] = {id:id, net:net};
  }
}
const out = [];
for (const d in has) for (const p of has[d]) {
  const w = at[p.x+','+p.y] || null;
  out.push({d:d, n:p.n, x:p.x, y:p.y, rot:p.rot,
            wire: w ? w.id : null, net: w ? w.net : ''});
}
return {pins: out};
"""

APPLY = r"""
const items = __ITEMS__;
let ok = 0, bad = [], made = 0;
for (const it of items) {
  try {
    if (it.wire) {
      const w = await eda.sch_PrimitiveWire.get(it.wire);
      if(!w) { bad.push([it.wire,'nf']); continue; }
      const t = w.toAsync(); t.setState_Net(it.net); await t.done(); ok++;
    } else if (it.net) {
      const dx = (Math.round(it.rot) % 360 === 180) ? -20 : 20;
      const nw = await eda.sch_PrimitiveWire.create([it.x, it.y, it.x+dx, it.y]);
      if(!nw) { bad.push([it.x+','+it.y,'wire-create-failed']); continue; }
      const t = nw.toAsync(); t.setState_Net(it.net); await t.done(); made++;
    } else { ok++; }
  } catch(e) { bad.push([it.wire || (it.x+','+it.y), String(e).slice(0,80)]); }
}
return {ok: ok, made: made, bad: bad};
"""


def ex(proj, doc, code, timeout=900, tries=2):
    last = ''
    for i in range(tries):
        rc, txt = G.call(proj, ['debug', 'exec', '--doc', doc, '--timeout', str(min(timeout, 600)),
                                '--code', code], timeout + 120)
        d = G.jl(txt) or {}
        val = (d.get('result') or d or {})
        if isinstance(val, dict) and 'value' in val:
            val = val['value']
        if rc == 0 and isinstance(val, dict):
            return val
        last = txt
        G.log('    debug exec 失败(rc=%d): %s' % (rc, txt.strip()[-120:]))
    raise RuntimeError('debug exec 失败: ' + last[-200:])


def scan(proj, doc, tgt):
    r = ex(proj, doc, SCAN % json.dumps(tgt, ensure_ascii=False))
    return r.get('pins') or []


def plan_of(pins, tgt):
    out, dels = [], []
    for p in pins:
        want = (tgt.get(p['d']) or {}).get(p['n'], '')
        if want in G.POWER:            # 电源脚由 netflag 绑定，导线只是空桩
            continue
        have = p['net'] or ''
        if have == want:
            continue
        if want == '':
            if p['wire']:
                dels.append(p['wire'])
        elif p['wire']:
            out.append({'wire': p['wire'], 'net': want, 'd': p['d'], 'n': p['n']})
        else:
            out.append({'x': p['x'], 'y': p['y'], 'rot': p['rot'], 'net': want,
                        'd': p['d'], 'n': p['n']})
    return out, dels


def del_wires(proj, doc, ids):
    if not ids:
        return 0
    n = 0
    for i in range(0, len(ids), 40):
        rc, txt = G.call(proj, ['sch', 'prim-delete', '--doc', doc,
                                '--ids', ','.join(ids[i:i + 40])], 900)
        if rc == 0:
            n += len(ids[i:i + 40])
        else:
            G.log('    prim-delete 失败: %s' % txt.strip()[-140:])
    return n


def netlist_pins(proj, doc):
    rc, txt = G.call(proj, ['sch', 'netlist', '--doc', doc], 1800)
    d = G.jl(txt) or {}
    path = (d.get('result') or {}).get('artifactPath')
    if not path or not os.path.exists(path):
        raise RuntimeError('网表导出失败: ' + txt.strip()[-200:])
    nl = json.load(open(path, encoding='utf-8'))
    out = {}
    for k, c in (nl.get('components') or {}).items():
        de = (c.get('props') or {}).get('Designator')
        if de in ('J1', 'J2', 'J3', 'J4'):
            out[de] = {str(p): ((v or {}).get('net') or '')
                       for p, v in (c.get('pinInfoMap') or {}).items()}
    return out


def one(proj, no, doc, tgt, dry):
    pins = scan(proj, doc, tgt)
    plan, dels = plan_of(pins, tgt)
    G.log('板%d: 连接器脚 %d，需改网 %d（新建导线 %d），需删空导线 %d'
          % (no, len(pins), len(plan), sum(1 for x in plan if not x.get('wire')), len(dels)))
    if dry:
        return 0, 0
    ok = made = 0
    for i in range(0, len(plan), 40):
        chunk = plan[i:i + 40]
        r = ex(proj, doc, APPLY.replace('__ITEMS__', json.dumps(chunk, ensure_ascii=False)))
        ok += r.get('ok', 0)
        made += r.get('made', 0)
        if r.get('bad'):
            G.log('   失败 %d: %s' % (len(r['bad']), r['bad'][:3]))
    deleted = del_wires(proj, doc, dels)
    G.call(proj, ['sch', 'save', '--doc', doc], 1800)
    G.log('板%d: 改 %d，新建 %d，删空导线 %d' % (no, ok, made, deleted))
    for attempt in (1, 2):
        pins = scan(proj, doc, tgt)
        left, dels = plan_of(pins, tgt)
        if not left and not dels:
            break
        G.log('板%d: 第%d次补改 网%d 空线%d' % (no, attempt, len(left), len(dels)))
        if left:
            r = ex(proj, doc, APPLY.replace('__ITEMS__', json.dumps(left, ensure_ascii=False)))
            ok += r.get('ok', 0)
            made += r.get('made', 0)
        del_wires(proj, doc, dels)
        G.call(proj, ['sch', 'save', '--doc', doc], 1800)
    nl = netlist_pins(proj, doc)
    bad = [(d, p, (nl.get(d) or {}).get(p, ''), tgt[d][p])
           for d in sorted(tgt) for p in sorted(tgt[d], key=int)
           if (nl.get(d) or {}).get(p, '') != tgt[d][p]]
    G.log('板%d: 导出网表复核 不一致 %d' % (no, len(bad)))
    for x in bad[:6]:
        G.log('   %s:%s 网表=%r 目标=%r' % x)
    return ok, len(bad)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('group')
    ap.add_argument('--boards', default='')
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    proj = G.proj_of(a.group)
    ds, tg = G.docs(a.group), G.target(a.group)
    want = [int(x) for x in a.boards.split(',')] if a.boards else sorted(ds)
    G.log('== %s proj=%s dry=%s 板=%s' % (a.group, proj, a.dry, want))
    tot_ok, tot_bad = 0, 0
    with G.lock('sch-sync-' + a.group):
        G.ensure_project(proj)
        for no in want:
            if not ds.get(no):
                G.log('板%d 无文档映射，跳过' % no)
                continue
            ok, bad = one(proj, no, ds[no]['sch'], tg[str(no)], a.dry)
            tot_ok += ok
            tot_bad += bad
    G.log('== 合计改 %d，网表不一致 %d' % (tot_ok, tot_bad))
    return 0 if tot_bad == 0 else 1


if __name__ == '__main__':
    raise SystemExit(main())
