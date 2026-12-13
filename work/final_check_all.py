#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""最终总验：合并网表逐脚比对 26 个连接器与期望交换映射。"""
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

OUT = '.work_route_20261205/final_check_all_20261213.json'
NEW_PROJ = '5218875c427a46369f7d4bcb0aa34f82'
PAGE = '0929d67f8e9eb887'
_stop = threading.Event()

JS = r'''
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
const byRef = {};
let i = 0;
while (i < lines.length) {
  if (lines[i].trim() === "(") {
    i++;
    const name = (lines[i] || "").trim();
    i++;
    while (i < lines.length && lines[i].trim() !== ")") {
      const parts = lines[i].trim().split(/\s+/);
      if (parts.length >= 2 && parts[0].charAt(0) === "J") {
        const k = parts[0].lastIndexOf("-");
        if (k > 0) {
          const ref = parts[0].slice(0, k), pin = parts[0].slice(k + 1);
          (byRef[ref] = byRef[ref] || {})[pin] = name;
        }
      }
      i++;
    }
    i++;
  } else {
    i++;
  }
}
return JSON.stringify({comps: comps, byRef: byRef});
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
        imp = json.load(open('.work_route_20261205/import_all_conns_20261213.json', encoding='utf-8'))
        expect_all = imp.get('expect_all') or {}
        des2board = {v['new_designator']: b for b, v in (imp.get('boards') or {}).items()}
        w = P.find_window()
        if not w:
            return 2
        if not P.open_project(w, NEW_PROJ):
            return 3
        v = P.exec_val(w, JS.replace('__PAGE__', PAGE), timeout=600)
        by_ref = (v or {}).get('byRef') or {}
        jcomps = [c for c in (v or {}).get('comps') or [] if str(c.get('ref', '')).startswith('J')]
        rec['jcomp_count'] = len(jcomps)
        rec['jcomps'] = jcomps
        bad = []
        for des in sorted(expect_all):
            board = des2board.get(des, '?')
            expect = expect_all[des]
            got = by_ref.get(des) or {}
            mm = []
            for n in range(1, 65):
                e = expect.get(str(n))
                g = got.get(str(n))
                if e is not None:
                    if g != e:
                        mm.append([n, e, g])
                elif g is not None and not str(g).startswith('UNCONNECTED'):
                    mm.append([n, None, g])
            rec.setdefault('per_board', {})[board] = {
                'des': des, 'expected': len(expect), 'got_pins': len(got), 'mismatches': mm}
            P.log('%-18s %s expect=%d got=%d mismatches=%d' % (board, des, len(expect), len(got), len(mm)))
            if mm:
                bad.append(board)
        rec['bad_boards'] = bad
        json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return 0 if (not bad and len(jcomps) == 26) else 5
    finally:
        _stop.set()


if __name__ == '__main__':
    with eda_lock(timeout=1800, tag='final-check-all'):
        raise SystemExit(main())
