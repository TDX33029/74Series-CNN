#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""独立复验：关页重开 Board2 P1 后重新导网表，逐脚比对交换后期望映射。"""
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

NEW_PROJ = '5218875c427a46369f7d4bcb0aa34f82'
PAGE = '0929d67f8e9eb887'
TAB = PAGE + '@' + NEW_PROJ
OUT = '.work_route_20261205/verify_copy_b01_20261213.json'
_stop = threading.Event()

JS = r'''
try { await eda.dmt_EditorControl.closeDocument("__TAB__"); } catch(e) {}
await new Promise(function(r){setTimeout(r,1500);});
const tab = await eda.dmt_EditorControl.openDocument("__PAGE__");
await new Promise(function(r){setTimeout(r,1500);});
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.documentType !== 1) return JSON.stringify({err: "not sch after reopen"});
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
        v = P.exec_val(w, JS.replace('__TAB__', TAB).replace('__PAGE__', PAGE), timeout=300)
        rec['raw'] = v
        got = (v or {}).get('pinNets') or {}
        mismatch = [{'pin': n, 'expected': expect.get(str(n)), 'got': got.get(str(n))}
                    for n in range(1, 65) if got.get(str(n)) != expect.get(str(n))]
        jcomps = [c for c in (v or {}).get('comps') or [] if str(c.get('ref', '')).startswith('J')]
        rec['mismatches'] = mismatch
        rec['jcomps'] = jcomps
        rec['got_pin_count'] = len(got)
        P.log('重开后 J 件=%s 脚数=%d mismatches=%d' % (jcomps, len(got), len(mismatch)))
        json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return 0 if (not mismatch and len(jcomps) == 1 and len(got) == 64) else 5
    finally:
        _stop.set()


if __name__ == '__main__':
    with eda_lock(timeout=900, tag='verify-copy-b01'):
        raise SystemExit(main())
