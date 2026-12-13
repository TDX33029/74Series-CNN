#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""试点（仅 pin11）：删带网名导线 -> 重建无名导线 + 端点标签 -> 保存重开 -> 查网表认网否。
认 -> 推广全64；不认 -> 回滚 pin11 到带网名导线（恢复双层现状）。全程记录。"""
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

OUT = '.work_route_20261205/pilot_wire_label_20261213.json'
NEW_PROJ = '5218875c427a46369f7d4bcb0aa34f82'
PAGE = '0929d67f8e9eb887'
TAB = PAGE + '@' + NEW_PROJ
PIN = 11
X1, Y1, X2 = 345, 710, 315  # pin11 (345,710) -> stub end (315,710)
NET = 'ARGMAX_START'
_stop = threading.Event()

NET11_JS = r'''
try { await eda.dmt_EditorControl.closeDocument("__TAB__"); } catch(e) {}
await new Promise(function(r){setTimeout(r,1500);});
const tab = await eda.dmt_EditorControl.openDocument("__PAGE__");
await new Promise(function(r){setTimeout(r,1500);});
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.documentType !== 1) return JSON.stringify({err: "not sch"});
const f = await eda.sch_ManufactureData.getNetlistFile("nl", "Protel2");
const rawText = await f.text();
const text = rawText.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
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
return JSON.stringify({pinNets: pinNets});
'''


def _hb():
    while not _stop.wait(45):
        try:
            heartbeat()
        except Exception:
            pass


def page_prims(w):
    rc, so = P.cli(['sch', 'list', '--window', w, '--include-page-primitives'], 600)
    d = P.jl(so) or {}
    return ((d.get('result') or {}).get('pagePrimitives') or {})


def find_wire(pp, x1, y1, x2):
    for x in pp.get('wires') or []:
        L = x.get('Line') or []
        if len(L) >= 4 and {L[0], L[1], L[2], L[3]} == {x1, y1, x2, y1}:
            return x
    return None


def main():
    t = threading.Thread(target=_hb, daemon=True)
    t.start()
    rec = {'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'stages': {}}
    try:
        w = P.find_window()
        if not w:
            return 2
        if not P.open_project(w, NEW_PROJ):
            return 3
        r = P.open_first_sch_page(w, PAGE)
        P.log('page open %s' % r)
        pp = page_prims(w)
        wire = find_wire(pp, X1, Y1, X2)
        rec['stages']['wire_before'] = wire
        P.log('wire before: %s' % wire)
        if not wire:
            rec['error'] = 'pin11 wire not found'
            json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            return 4
        rc, so = P.cli(['sch', 'prim-delete', '--window', w, '--ids', wire['primitiveId']], 600)
        rec['stages']['delete_wire'] = {'rc': rc, 'tail': so[-400:]}
        P.log('delete wire rc=%d' % rc)
        pp2 = page_prims(w)
        gone = find_wire(pp2, X1, Y1, X2) is None
        rec['stages']['wire_gone'] = gone
        P.log('wire gone=%s wires_left=%d attrs_left=%d'
              % (gone, len(pp2.get('wires') or []), len(pp2.get('attributes') or [])))
        if not gone:
            rec['error'] = 'wire delete no-op, abort pilot'
            json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            return 4
        rc1, so1 = P.cli(['sch', 'wire', '--window', w,
                          '--points', '[[%d,%d],[%d,%d]]' % (X1, Y1, X2, Y1)], 180)
        rc2, so2 = P.cli(['sch', 'netflag', '--window', w, '--kind', 'net_label',
                          '--net', NET, '--x', str(X2), '--y', str(Y1)], 180)
        rec['stages']['rebuild'] = {'wire_rc': rc1, 'label_rc': rc2}
        P.log('rebuild wire=%d label=%d' % (rc1, rc2))
        rc, so = P.cli(['sch', 'save', '--window', w], 300)
        rec['stages']['save'] = {'rc': rc, 'saved_true': '"saved": true' in so}
        P.log('save %s' % rec['stages']['save'])
        v = P.exec_val(w, NET11_JS.replace('__TAB__', TAB).replace('__PAGE__', PAGE), timeout=300)
        pin_nets = (v or {}).get('pinNets') or {}
        got11 = pin_nets.get('11')
        rec['stages']['after_reopen'] = {'pin11': got11, 'pins_total': len(pin_nets)}
        P.log('after reopen pin11=%r total_pins=%d' % (got11, len(pin_nets)))
        if got11 == NET and len(pin_nets) == 64:
            rec['verdict'] = 'pilot_ok: netless wire + label works'
            json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            return 0
        # 回滚：删试点导线，建带网名导线
        P.log('试点失败 clock 回滚 pin11 …')
        pp3 = page_prims(w)
        w3 = find_wire(pp3, X1, Y1, X2)
        if w3:
            P.cli(['sch', 'prim-delete', '--window', w, '--ids', w3['primitiveId']], 600)
        rc1, so1 = P.cli(['sch', 'wire', '--window', w,
                          '--points', '[[%d,%d],[%d,%d]]' % (X1, Y1, X2, Y1),
                          '--net', NET], 180)
        rec['stages']['rollback_wire_rc'] = rc1
        rc, so = P.cli(['sch', 'save', '--window', w], 300)
        rec['stages']['rollback_save'] = {'rc': rc, 'saved_true': '"saved": true' in so}
        v2 = P.exec_val(w, NET11_JS.replace('__TAB__', TAB).replace('__PAGE__', PAGE), timeout=300)
        rec['stages']['rollback_reopen'] = {'pin11': ((v2 or {}).get('pinNets') or {}).get('11')}
        P.log('rollback pin11=%r' % rec['stages']['rollback_reopen']['pin11'])
        rec['verdict'] = 'pilot_fail_rolled_back'
        json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return 5
    finally:
        _stop.set()


if __name__ == '__main__':
    with eda_lock(timeout=1800, tag='pilot-wire-label'):
        raise SystemExit(main())
