#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""复制 B01 的 J20001 到 74CNN-BRD-CONN 的 Board2 P1 原页，网名左右两列水平交换（2026-12-13）。

做法（typed CLI，活动页路由；--page/--doc 依赖已损坏的文档清单接口不用）：
  open 新工程 -> openDocument(Board2 P1) -> sch place 同器件同位号@(375,600)
  -> sch list --include-pins 读回真实脚位 -> 每脚 sch wire 短桩(--net=交换后网名)
  + sch netflag --kind net_label 同名标签 -> sch save -> getNetlistFile 逐脚核对。
交换规则：每行 (奇脚,偶脚) 互换网名；orig 来自 conn_overview 的 B01 pin_nets。
每脚结果即时落盘 OUT。任一脚验证不一致 -> 退出码非 0。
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

OUT = '.work_route_20261205/copy_b01_conn_20261213.json'
NEW_PROJ = '5218875c427a46369f7d4bcb0aa34f82'
PAGE = '0929d67f8e9eb887'  # Board2 P1
LIB = '0819f05c4eef4c71ace90d822a990e87'
DEV = '3e4ee5c25edc40398db21a166f54374a'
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
      if (parts.length >= 2 && parts[0].indexOf("J20001-") === 0) {
        pinNets[parts[0].slice(7)] = name;
      }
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


def find_comp(obj, des):
    if isinstance(obj, dict):
        if obj.get('designator') == des:
            return obj
        for v in obj.values():
            r = find_comp(v, des)
            if r:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = find_comp(v, des)
            if r:
                return r
    return None


def swapped(orig):
    out = {}
    for r in range(1, 33):
        o, e = 2 * r - 1, 2 * r
        out[str(o)] = orig[str(e)]
        out[str(e)] = orig[str(o)]
    return out


def save_rec(rec):
    json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def main():
    t = threading.Thread(target=_hb, daemon=True)
    t.start()
    rec = {'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'pins': {}}
    try:
        ov = json.load(open('.work_route_20261205/conn_overview_20261213.json', encoding='utf-8'))
        orig = None
        for p in ov['projects'].values():
            for b in p.get('boards') or []:
                if b.get('board') == 'B01_SUPERVISOR':
                    orig = (b['j_components'][0])['pin_nets']
        assert orig and len(orig) == 64, 'orig pin_nets incomplete'
        expect = swapped(orig)
        rec['expected_swapped'] = expect
        rec['orig'] = orig
        w = P.find_window()
        if not w:
            return 2
        rec['window'] = w
        P.log('open 新工程 …')
        if not P.open_project(w, NEW_PROJ):
            rec['error'] = 'open new project failed'
            save_rec(rec)
            return 3
        cur = P.current_project(w)
        rec['project'] = cur
        P.log('前台 %s' % cur)
        r = P.open_first_sch_page(w, PAGE)
        rec['open_page'] = r
        P.log('Board2 P1 open -> %s' % r)
        if not (isinstance(r, dict) and r.get('t') == 1):
            return 4
        # 既有 J20001?
        rc, so = P.cli(['sch', 'list', '--window', w, '--include-pins'], 600)
        d = P.jl(so) or {}
        comp = find_comp(d, 'J20001')
        rec['list_before_rc'] = rc
        if comp is None:
            P.log('放置 J20001 @(375,600) …')
            rc, so = P.cli(['sch', 'place', '--window', w, '--lib', LIB, '--uuid', DEV,
                            '--x', '375', '--y', '600', '--rotation', '0',
                            '--designator', 'J20001'], 300)
            rec['place'] = {'rc': rc, 'tail': so[-1000:]}
            P.log('place rc=%d' % rc)
            rc, so = P.cli(['sch', 'list', '--window', w, '--include-pins'], 600)
            d = P.jl(so) or {}
            comp = find_comp(d, 'J20001')
            rec['list_after_place_rc'] = rc
        if comp is None:
            rec['error'] = 'J20001 not placed/readback failed'
            save_rec(rec)
            return 4
        rec['placed'] = {k: comp.get(k) for k in ('designator', 'x', 'y', 'rotation', 'mirror', 'primitiveId')}
        rec['placed']['device'] = comp.get('device')
        pins = comp.get('pins') or []
        rec['placed_pin_count'] = len(pins)
        P.log('已放/已读 J20001 pins=%d @(x=%s,y=%s)' % (len(pins), comp.get('x'), comp.get('y')))
        if len(pins) != 64:
            rec['error'] = 'pin count %d != 64' % len(pins)
            save_rec(rec)
            return 4
        by_num = {str(p['pinNumber']): p for p in pins}
        for n in range(1, 65):
            p = by_num.get(str(n))
            if not p:
                rec['pins'][str(n)] = {'error': 'pin missing in readback'}
                continue
            x, y = p['x'], p['y']
            ex = x - 30 if p.get('rotation') == 180 else x + 30
            net = expect[str(n)]
            rc1, so1 = P.cli(['sch', 'wire', '--window', w,
                              '--points', '[[%s,%s],[%s,%s]]' % (x, y, ex, y),
                              '--net', net], 180)
            rc2, so2 = P.cli(['sch', 'netflag', '--window', w, '--kind', 'net_label',
                              '--net', net, '--x', str(ex), '--y', str(y)], 180)
            rec['pins'][str(n)] = {'from': [x, y], 'to': [ex, y], 'net': net,
                                   'orig_net': orig[str(n)], 'wire_rc': rc1, 'label_rc': rc2,
                                   'wire_tail': so1[-300:] if rc1 else '',
                                   'label_tail': so2[-300:] if rc2 else ''}
            P.log('pin %2d (%s,%s)->(%s,%s) net=%s wire=%d label=%d'
                  % (n, x, y, ex, y, net, rc1, rc2))
            save_rec(rec)
        rc, so = P.cli(['sch', 'save', '--window', w], 300)
        rec['save'] = {'rc': rc, 'tail': so[-1000:]}
        P.log('save rc=%d' % rc)
        save_rec(rec)
        # 验证：重新打开页面取网表（openDocument 同页，读已保存状态）
        v = P.exec_val(w, VERIFY_JS.replace('__PAGE__', PAGE), timeout=300)
        rec['verify_raw'] = v
        got = (v or {}).get('pinNets') or {}
        mismatch = []
        for n in range(1, 65):
            k = str(n)
            if got.get(k) != expect[k]:
                mismatch.append({'pin': n, 'expected': expect[k], 'got': got.get(k)})
        rec['mismatches'] = mismatch
        jcomps = [c for c in (v or {}).get('comps') or [] if str(c.get('ref', '')).startswith('J')]
        rec['verify_jcomps'] = jcomps
        P.log('verify: J 件=%s mismatches=%d' % (jcomps, len(mismatch)))
        save_rec(rec)
        ok_pins = all(rec['pins'].get(str(n), {}).get('wire_rc') == 0 and
                      rec['pins'].get(str(n), {}).get('label_rc') == 0 for n in range(1, 65))
        return 0 if (ok_pins and not mismatch and len(jcomps) == 1) else 5
    finally:
        _stop.set()


if __name__ == '__main__':
    with eda_lock(timeout=3600, tag='copy-b01-conn'):
        raise SystemExit(main())
