#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""补漏两脚：B03-4/J20204 pin21（缺标签）、B03-6/J20206 pin35（缺线+标签）。补后存盘重开复验。"""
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

OUT = '.work_route_20261205/fix_two_pins_20261213.json'
NEW_PROJ = '5218875c427a46369f7d4bcb0aa34f82'
FIXES = [
    ('B03-4_MEMORY', 'J20204', 21),
    ('B03-6_MEMORY', 'J20206', 35),
]
_stop = threading.Event()

VERIFY_JS = r'''
try { await eda.dmt_EditorControl.closeDocument("__TAB__"); } catch(e) {}
await new Promise(function(r){setTimeout(r,1200);});
const tab = await eda.dmt_EditorControl.openDocument("__PAGE__");
await new Promise(function(r){setTimeout(r,1200);});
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
      if (parts.length >= 2 && (parts[0].indexOf("J20204-") === 0 || parts[0].indexOf("J20206-") === 0)) {
        pinNets[parts[0]] = name;
      }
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


def main():
    t = threading.Thread(target=_hb, daemon=True)
    t.start()
    rec = {'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'fixes': []}
    try:
        imp = json.load(open('.work_route_20261205/import_all_conns_20261213.json', encoding='utf-8'))
        expect_all = imp.get('expect_all') or {}
        pages = imp.get('pages_final') or {}
        w = P.find_window()
        if not w:
            return 2
        if not P.open_project(w, NEW_PROJ):
            return 3
        ok_all = True
        for board, des, pin in FIXES:
            frec = {'board': board, 'designator': des, 'pin': pin}
            rec['fixes'].append(frec)
            expect_net = expect_all[des][str(pin)]
            frec['expected_net'] = expect_net
            pu = pages[board]
            r = P.open_first_sch_page(w, pu)
            frec['open'] = r
            rc, so = P.cli(['sch', 'list', '--window', w, '--include-pins', '--include-page-primitives'], 600)
            d = P.jl(so) or {}
            res = d.get('result') or {}
            comp = None
            for c in res.get('components') or []:
                if isinstance(c, dict) and c.get('designator') == des:
                    comp = c
                    break
            pp = res.get('pagePrimitives') or {}
            pins = {str(x['pinNumber']): x for x in (comp or {}).get('pins') or []}
            p = pins.get(str(pin))
            frec['pin_readback'] = p
            if not p:
                frec['error'] = 'pin not in readback, comp=%s' % (comp is not None)
                ok_all = False
                continue
            ex = p['x'] - 30 if p.get('rotation') == 180 else p['x'] + 30
            lines = set()
            for x in pp.get('wires') or []:
                L = x.get('Line') or []
                if len(L) >= 4:
                    lines.add(tuple(sorted([(L[0], L[1]), (L[2], L[3])])))
            key = tuple(sorted([(p['x'], p['y']), (ex, p['y'])]))
            frec['wire_exists_before'] = key in lines
            if key not in lines:
                rc1, so1 = P.cli(['sch', 'wire', '--window', w,
                                  '--points', '[[%s,%s],[%s,%s]]' % (p['x'], p['y'], ex, p['y'])], 180)
                frec['wire_rc'] = rc1
            rc2, so2 = P.cli(['sch', 'netflag', '--window', w, '--kind', 'net_label',
                             '--net', expect_net, '--x', str(ex), '--y', str(p['y'])], 180)
            frec['label_rc'] = rc2
            rc, so = P.cli(['sch', 'save', '--window', w], 300)
            frec['save'] = {'rc': rc, 'saved_true': '"saved": true' in so}
            P.log('%s %s pin%d net=%s wire_before=%s wire_rc=%s label_rc=%d save=%s'
                  % (board, des, pin, expect_net, frec['wire_exists_before'],
                     frec.get('wire_rc'), rc2, frec['save']['saved_true']))
            if rc2 != 0 or not frec['save']['saved_true']:
                ok_all = False
            json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        # 重开复验两脚网名（合并网表含两页）
        pu_b34 = pages['B03-4_MEMORY']
        v = P.exec_val(w, VERIFY_JS.replace('__TAB__', pu_b34 + '@' + NEW_PROJ).replace('__PAGE__', pu_b34),
                       timeout=300)
        pn = (v or {}).get('pinNets') or {}
        rec['verify_after_reopen'] = {
            'J20204-21': pn.get('J20204-21'),
            'J20206-35': pn.get('J20206-35'),
            'expect_J20204-21': expect_all['J20204']['21'],
            'expect_J20206-35': expect_all['J20206']['35'],
            'total_J20204_pins': sum(1 for k in pn if k.startswith('J20204-')),
            'total_J20206_pins': sum(1 for k in pn if k.startswith('J20206-')),
        }
        P.log('reopen verify %s' % rec['verify_after_reopen'])
        ok_all = ok_all and rec['verify_after_reopen']['J20204-21'] == expect_all['J20204']['21'] \
            and rec['verify_after_reopen']['J20206-35'] == expect_all['J20206']['35'] \
            and rec['verify_after_reopen']['total_J20204_pins'] == 64 \
            and rec['verify_after_reopen']['total_J20206_pins'] == 64
        json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return 0 if ok_all else 5
    finally:
        _stop.set()


if __name__ == '__main__':
    with eda_lock(timeout=1800, tag='fix-two-pins'):
        raise SystemExit(main())
