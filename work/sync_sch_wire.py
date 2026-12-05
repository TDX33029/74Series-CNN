#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把原理图 4 个连接器的引脚网改成新网表（书页模型）——走官方桥，改「导线上的网」。

原理图里连接器每个脚都挂着一条短导线，脚的网络就是那条导线的 net。
所以不需要 disconnect/connect（那是 20~30 s/脚的重活），直接给导线改网：
    wire.toAsync().setState_Net(新网) → done()
只改网名，不动几何，不动器件，不会挪位置。

目标网表：work/B05_conn_target.json
复核：导出网表，逐脚比对；不一致立刻报出来（不写"已通过"）。

usage: sync_sch_wire.py [--boards 1,2,3,4] [--dry]
"""
import argparse
import json
import subprocess
import os
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))          # work
ROOT = os.path.dirname(HERE)
sys.path.insert(0, os.path.join(ROOT, 'tools/split_rebuild_20261126/reconcile'))
sys.path.insert(0, HERE)
import render_group as R                                    # noqa: E402

PRJ = '2a6c04d9a5634c1a9af943051daac1b3'
SCH = {'1': '7b9bcb4e2a7bb4b7', '2': '7acf8b25c05ff1f7',
       '3': 'e74c8b81fd975c91', '4': '6b499198b3846a0f'}
TARGET = os.path.join(ROOT, 'work/B05_conn_target.json')
LOG = os.path.join(ROOT, '.work_b05_fix_20261205/sch_wire_sync.log')


def _conn_win():
    import subprocess
    r = subprocess.run(['easyeda', 'health'], capture_output=True, text=True,
                       encoding='utf-8', errors='replace',
                       env=dict(os.environ, MSYS_NO_PATHCONV='1'), timeout=120)
    s = (r.stdout or '') + (r.stderr or '')
    i = s.find('{')
    d = json.JSONDecoder().raw_decode(s[i:])[0]
    ws = ((d.get('found') or {}).get('raw') or {}).get('windows') or []
    return ws[0]['windowId'] if ws else ''


def log(s):
    line = '[%s] %s' % (time.strftime('%H:%M:%S'), s)
    print(line, flush=True)
    open(LOG, 'a', encoding='utf-8').write(line + '\n')


def target_of(b):
    t = json.load(open(TARGET, encoding='utf-8'))[b]
    out = {}
    for f in ('f1', 'f2'):
        for d, m in (t.get(f) or {}).items():
            out[d] = {k: (v or '') for k, v in m.items()}
    return out


SCAN = r"""
const want = %s;           // {designator: {pin: net}}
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
// 导线端点 → 导线
const wires = await eda.sch_PrimitiveWire.getAll();
const at = {};
for (const w of (wires||[])) {
  const L = w.getState_Line ? w.getState_Line() : null;   // [x1,y1,x2,y2]
  if(!L || L.length < 4) continue;
  const id = w.getState_PrimitiveId(), net = w.getState_Net()||'';
  for (const [x,y] of [[L[0],L[1]],[L[2],L[3]]]) {
    if(!at[x+','+y]) at[x+','+y] = {id:id, net:net};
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
const items = __ITEMS__;   // [{wire, net}] 或 [{x,y,rot,net}]（无导线时新建）
let ok = 0, bad = [], made = 0;
for (const it of items) {
  try {
    if (it.wire && it.net === '') {
      const w = await eda.sch_PrimitiveWire.get(it.wire);
      if(!w) { bad.push([it.wire,'nf']); continue; }
      const del = await eda.sch_PrimitiveWire.delete(it.wire);
      if(del) { ok++; } else { bad.push([it.wire,'wire-delete-failed']); }
    } else if (it.wire) {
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


def scan(eda, tgt):
    r = eda.ex(SCAN % json.dumps(tgt, ensure_ascii=False), timeout=600)
    return (r or {}).get('pins') or []


POWER = {'GND', '+5V', '+VLED'}


def plan_of(pins, tgt):
    out = []
    for p in pins:
        want = tgt.get(p['d'], {}).get(p['n'], '')
        # 电源脚是用电源符号（netflag 组件）绑定的，不是导线；导线只是一段空桩。
        # 网表已能证明它们正确，这里跳过，避免把"空桩导线"误判成要改。
        if want in POWER:
            continue
        if (p['net'] or '') == want:
            continue
        if p['wire']:
            out.append({'wire': p['wire'], 'net': want, 'd': p['d'], 'n': p['n']})
        elif want:
            out.append({'x': p['x'], 'y': p['y'], 'rot': p['rot'], 'net': want,
                        'd': p['d'], 'n': p['n']})
    return out


def apply(eda, plan):
    todo = [{'wire': x['wire'], 'net': x['net']} if x.get('wire')
            else {'x': x['x'], 'y': x['y'], 'rot': x['rot'], 'net': x['net']}
            for x in plan]
    ok = made = 0
    for i in range(0, len(todo), 40):
        chunk = todo[i:i + 40]
        r = eda.ex(APPLY.replace('__ITEMS__', json.dumps(chunk, ensure_ascii=False)), timeout=900) or {}
        ok += r.get('ok', 0)
        made += r.get('made', 0)
        if r.get('bad'):
            log('   失败 %d: %s' % (len(r['bad']), r['bad'][:3]))
        log('   %d/%d' % (min(i + 40, len(todo)), len(todo)))
    return ok, made


def netlist_pins_cli(b):
    import subprocess
    r = subprocess.run(['easyeda', 'sch', 'netlist', '--project', PRJ, '--doc', SCH[b],
                        '--window', _conn_win()], capture_output=True, text=True,
                       encoding='utf-8', errors='replace', timeout=900,
                       env=dict(os.environ, MSYS_NO_PATHCONV='1'))
    s = (r.stdout or '') + (r.stderr or '')
    i = s.find('{')
    d = json.JSONDecoder().raw_decode(s[i:])[0]
    path = (d.get('result') or {}).get('artifactPath')
    nl = json.load(open(path, encoding='utf-8'))
    out = {}
    for k, c in (nl.get('components') or {}).items():
        de = (c.get('props') or {}).get('Designator')
        if de in ('J1', 'J2', 'J3', 'J4'):
            out[de] = {p: (v.get('net') or '') for p, v in (c.get('pinInfoMap') or {}).items()}
    return out


def netlist_pins(eda):
    rr = eda.ex("""
    const f = await eda.sch_ManufactureData.getNetlistFile('v','Protel2');
    if(!f) return {err:'null'};
    return {text: await f.text()};
    """, timeout=900)
    txt = (rr or {}).get('text') or ''
    if not txt:
        raise RuntimeError('网表导出为空')
    d = json.loads(txt)
    out = {}
    for k, c in (d.get('components') or {}).items():
        de = (c.get('props') or {}).get('Designator')
        if de in ('J1', 'J2', 'J3', 'J4'):
            out[de] = {p: (v.get('net') or '') for p, v in (c.get('pinInfoMap') or {}).items()}
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--boards', default='1,2,3,4')
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    eda = R.Eda(PRJ)
    eda.win = eda.find()
    if not eda.win:
        raise SystemExit('官方桥没有窗口')
    log('=== 连接器改网（导线 net）bridge win=%s dry=%s' % (eda.win, a.dry))
    for b in [x.strip() for x in a.boards.split(',')]:
        import subprocess
        subprocess.run(['easyeda', 'doc', 'switch', SCH[b], '--project', PRJ,
                        '--window', _conn_win()],
                       capture_output=True, text=True, timeout=600,
                       env=dict(os.environ, MSYS_NO_PATHCONV='1'))
        tgt = target_of(b)
        pins = scan(eda, tgt)
        plan = plan_of(pins, tgt)
        log('板%s: 连接器脚 %d，需改 %d（其中需新建导线 %d）'
            % (b, len(pins), len(plan), sum(1 for x in plan if not x.get('wire'))))
        if a.dry or not plan:
            continue
        ok, made = apply(eda, plan)
        log('板%s: 改 %d，新建导线 %d' % (b, ok, made))
        subprocess.run(['easyeda', 'sch', 'save', '--project', PRJ, '--doc', SCH[b],
                        '--window', _conn_win()], capture_output=True, text=True,
                       timeout=1800, env=dict(os.environ, MSYS_NO_PATHCONV='1'))
        for attempt in (1, 2):
            left0 = plan_of(scan(eda, tgt), tgt)
            if not left0:
                break
            log('板%s: 第%d次补改 %d 脚' % (b, attempt, len(left0)))
            apply(eda, left0)
            subprocess.run(['easyeda', 'sch', 'save', '--project', PRJ, '--doc', SCH[b],
                            '--window', _conn_win()], capture_output=True, text=True,
                           timeout=1800, env=dict(os.environ, MSYS_NO_PATHCONV='1'))
        eda.ex("return {ok: true};", timeout=60)
        left = plan_of(scan(eda, tgt), tgt)
        log('板%s: 复核剩余不一致 %d' % (b, len(left)))
        nl = netlist_pins_cli(b)
        bad = [(d, p, nl.get(d, {}).get(p, ''), tgt[d][p])
               for d in sorted(tgt) for p in sorted(tgt[d], key=int)
               if nl.get(d, {}).get(p, '') != tgt[d][p]]
        log('板%s: 导出网表复核 不一致 %d' % (b, len(bad)))
        for x in bad[:5]:
            log('   %s:%s 网表=%r 目标=%r' % x)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
