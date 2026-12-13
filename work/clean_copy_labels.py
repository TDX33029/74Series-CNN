#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""删掉复制时多出来的一层端点 net_label 属性，保留导线自带 Name 属性（2026-12-13）。

依据（target_prims 实测）：每脚两个 Name 属性都挂在导线上——一套在桩线端点
（435/315,y，CLI netflag 所建），一套在导线中点（导线自带）。删端点套 64 个，
sch save 后重新导网表逐脚复验必须与交换期望完全一致，再导出图片目检。
"""
import json
import os
import sys
import threading
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import probe_boards_20261213 as P  # noqa: E402
from edalock import eda_lock, heartbeat  # noqa: E402

OUT = '.work_route_20261205/clean_copy_labels_20261213.json'
NEW_PROJ = '5218875c427a46369f7d4bcb0aa34f82'
PAGE = '0929d67f8e9eb887'
_stop = threading.Event()

VERIFY_JS = r'''
const tab = await eda.dmt_EditorControl.openDocument("__PAGE__");
await new Promise(function(r){setTimeout(r,1200);});
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.documentType !== 1) return JSON.stringify({err: "not sch"});
const f = await eda.sch_ManufactureData.getNetlistFile("nl", "Protel2");
const rawText = await f.text();
const text = rawText.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
const comps = [];
const re = /\nDESIGNATOR\n([^\n]+)\nFOOTPRINT\n([^\n]*)\nPARTTYPE\n([^\n]*)/g;
let m;
while ((m = re.exec(text)) !== null) comps.push({ref: m[1].trim(), fp: m[2].trim(), pt: m[3].trim()});
const lines = text.split("\n");
const pinNets = {};
let i = 0;
while (i < lines.length) {
  if (lines[i].trim() === "(") {
    i++;
    const name = (lines[i] || "").trim();
    i++;
    while (i < lines.length && lines[i].trim() !== ")") {
      const parts = lines[i].trim().split(/\s+/);
      if (parts.length >= 2 && parts[0].indexOf("J20001-") === 0) pinNets[parts[0].slice(7)] = name;
      i++;
    }
    i++;
  } else {
    i++;
  }
}
return JSON.stringify({comps: comps, pinNets: pinNets});
'''


def _hb():
    while not _stop.wait(45):
        try:
            heartbeat()
        except Exception:
            pass


def main():
    t = threading.Thread(target=_hb, daemon=True)
    t.start()
    rec = {'at': time.strftime('%Y-%m-%d %H:%M:%S')}
    try:
        expect = (json.load(open('.work_route_20261205/copy_b01_conn_20261213.json',
                                  encoding='utf-8')) or {}).get('expected_swapped') or {}
        w = P.find_window()
        if not w:
            return 2
        if not P.open_project(w, NEW_PROJ):
            rec['error'] = 'open failed'
            return 3
        r = P.open_first_sch_page(w, PAGE)
        P.log('Board2 P1 open -> %s' % r)
        if not (isinstance(r, dict) and r.get('t') == 1):
            return 4
        rc, so = P.cli(['sch', 'list', '--window', w, '--include-page-primitives'], 600)
        d = P.jl(so) or {}
        pp = ((d.get('result') or {}).get('pagePrimitives') or {})
        wires = {x['primitiveId']: x for x in pp.get('wires') or []}
        ends = set()
        for x in wires.values():
            L = x.get('Line') or []
            if len(L) >= 4:
                ends.add((L[0], L[1]))
                ends.add((L[2], L[3]))
        victim = []
        for a in pp.get('attributes') or []:
            if a.get('Key') != 'Name':
                continue
            if a.get('Value') in ('', '={Manufacturer Part}'):
                continue
            if a.get('ParentPrimitiveId') in wires and (a.get('X'), a.get('Y')) in ends:
                victim.append(a['primitiveId'])
        rec['victim_count'] = len(victim)
        rec['victim_ids'] = victim
        P.log('待删端点标签 %d' % len(victim))
        if len(victim) != 64:
            rec['error'] = 'victim count != 64, abort delete'
            json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            return 4
        rc, so = P.cli(['sch', 'prim-delete', '--window', w, '--no-cascade',
                        '--ids', ','.join(victim)], 600)
        rec['delete'] = {'rc': rc, 'tail': so[-800:]}
        P.log('prim-delete rc=%d' % rc)
        rc, so = P.cli(['sch', 'save', '--window', w], 300)
        rec['save'] = {'rc': rc, 'saved_true': '"saved": true' in so, 'tail': so[-500:]}
        P.log('save rc=%d saved_true=%s' % (rc, rec['save']['saved_true']))
        v = P.exec_val(w, VERIFY_JS.replace('__PAGE__', PAGE), timeout=300)
        got = (v or {}).get('pinNets') or {}
        mismatch = [{'pin': n, 'expected': expect.get(str(n)), 'got': got.get(str(n))}
                    for n in range(1, 65) if got.get(str(n)) != expect.get(str(n))]
        jcomps = [c for c in (v or {}).get('comps') or [] if str(c.get('ref', '')).startswith('J')]
        rec['verify'] = {'jcomps': jcomps, 'pin_count': len(got), 'mismatches': mismatch}
        P.log('verify J=%s pins=%d mismatches=%d' % (jcomps, len(got), len(mismatch)))
        json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        ok = (rec['delete']['rc'] == 0 and rc == 0 and not mismatch
              and len(jcomps) == 1 and len(got) == 64)
        return 0 if ok else 5
    finally:
        _stop.set()


if __name__ == '__main__':
    with eda_lock(timeout=1800, tag='clean-copy-labels'):
        raise SystemExit(main())
