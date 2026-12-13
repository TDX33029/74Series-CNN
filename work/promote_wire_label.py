#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""推广试点结论到全部 64 脚：带名导线 -> 无名导线 + 端点 net_label（单层显示）。

每脚：按 copy 记录的 from/to 找导线；Net 已为空的跳过（试点脚）；否则删导线、
建无名导线、建端点标签。全完：save -> 关页重开 -> 网表逐脚比对 + 直读计数 + SVG 计数。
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

OUT = '.work_route_20261205/promote_wire_label_20261213.json'
NEW_PROJ = '5218875c427a46369f7d4bcb0aa34f82'
PAGE = '0929d67f8e9eb887'
TAB = PAGE + '@' + NEW_PROJ
_stop = threading.Event()

VERIFY_JS = r'''
try { await eda.dmt_EditorControl.closeDocument("__TAB__"); } catch(e) {}
await new Promise(function(r){setTimeout(r,1500);});
const tab = await eda.dmt_EditorControl.openDocument("__PAGE__");
await new Promise(function(r){setTimeout(r,1500);});
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.documentType !== 1) return JSON.stringify({err: "not sch"});
const aids = await eda.sch_PrimitiveAttribute.getAllPrimitiveId();
let netTotal = 0, netVisible = 0;
for (const id of aids) {
  try {
    const o = await eda.sch_PrimitiveAttribute.get(id);
    if (!o) continue;
    if (o.getState_Key && o.getState_Key() === 'Name') {
      const v = o.getState_Value ? o.getState_Value() : '';
      if (v !== '' && v !== '={Manufacturer Part}') {
        netTotal++;
        if (o.getState_ValueVisible && o.getState_ValueVisible()) netVisible++;
      }
    }
  } catch(e) {}
}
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
return JSON.stringify({attrIds: aids ? aids.length : -1, netTotal: netTotal, netVisible: netVisible, comps: comps, pinNets: pinNets});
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


def find_wire(pp, frm, to):
    want = {frm[0], frm[1], to[0], to[1]}
    for x in pp.get('wires') or []:
        L = x.get('Line') or []
        if len(L) >= 4 and set(L[:4]) == want:
            return x
    return None


def save_rec(rec):
    json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def main():
    t = threading.Thread(target=_hb, daemon=True)
    t.start()
    rec = {'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'pins': {}}
    try:
        copy = json.load(open('.work_route_20261205/copy_b01_conn_20261213.json', encoding='utf-8'))
        expect = copy.get('expected_swapped') or {}
        pinrec = copy.get('pins') or {}
        w = P.find_window()
        if not w:
            return 2
        if not P.open_project(w, NEW_PROJ):
            return 3
        r = P.open_first_sch_page(w, PAGE)
        P.log('page open %s' % r)
        pp = page_prims(w)
        for n in range(1, 65):
            info = pinrec[str(n)]
            frm, to, net = info['from'], info['to'], expect[str(n)]
            wire = find_wire(pp, frm, to)
            if wire is None:
                rec['pins'][str(n)] = {'status': 'wire_not_found'}
                P.log('pin %2d wire 未找到' % n)
                continue
            if not wire.get('Net'):
                rec['pins'][str(n)] = {'status': 'skip_already_netless'}
                P.log('pin %2d 已是无名导线，跳过' % n)
                continue
            rc, so = P.cli(['sch', 'prim-delete', '--window', w, '--ids', wire['primitiveId']], 600)
            if rc != 0:
                rec['pins'][str(n)] = {'status': 'delete_fail', 'rc': rc}
                P.log('pin %2d delete rc=%d' % (n, rc))
                save_rec(rec)
                continue
            rc1, _ = P.cli(['sch', 'wire', '--window', w,
                            '--points', '[[%s,%s],[%s,%s]]' % (frm[0], frm[1], to[0], to[1])], 180)
            rc2, _ = P.cli(['sch', 'netflag', '--window', w, '--kind', 'net_label',
                            '--net', net, '--x', str(to[0]), '--y', str(to[1])], 180)
            rec['pins'][str(n)] = {'status': 'rebuilt', 'delete_rc': rc, 'wire_rc': rc1, 'label_rc': rc2}
            P.log('pin %2d rebuilt net=%s wire=%d label=%d' % (n, net, rc1, rc2))
            if n % 16 == 0:
                save_rec(rec)
                pp = page_prims(w)  # 定期刷新 wire 索引（id 已变）
        save_rec(rec)
        rc, so = P.cli(['sch', 'save', '--window', w], 300)
        rec['save'] = {'rc': rc, 'saved_true': '"saved": true' in so}
        P.log('save %s' % rec['save'])
        # 刷新索引后再核（以防中途 id 变化漏改）
        pp = page_prims(w)
        still_named = []
        for n in range(1, 65):
            info = pinrec[str(n)]
            wire = find_wire(pp, info['from'], info['to'])
            if wire is None or wire.get('Net'):
                still_named.append(n)
        rec['still_named_after'] = still_named
        P.log('仍带名/未找到: %s' % still_named)
        v = P.exec_val(w, VERIFY_JS.replace('__TAB__', TAB).replace('__PAGE__', PAGE), timeout=300)
        got = (v or {}).get('pinNets') or {}
        mismatch = [{'pin': n, 'expected': expect.get(str(n)), 'got': got.get(str(n))}
                    for n in range(1, 65) if got.get(str(n)) != expect.get(str(n))]
        jcomps = [c for c in (v or {}).get('comps') or [] if str(c.get('ref', '')).startswith('J')]
        rec['verify'] = {'attrIds': (v or {}).get('attrIds'), 'netTotal': (v or {}).get('netTotal'),
                         'netVisible': (v or {}).get('netVisible'), 'jcomps': jcomps,
                         'pin_count': len(got), 'mismatches': mismatch}
        P.log('verify reopen: total=%s visible=%s pins=%d mismatches=%d'
              % (rec['verify']['netTotal'], rec['verify']['netVisible'], len(got), len(mismatch)))
        rc2, so2 = P.cli(['sch', 'export-image', '--window', w, '--format', 'svg',
                          '--out', ROOT + '/.work_route_20261205/copy_b01_conn_promoted.svg'], 600)
        svg = ''
        try:
            svg = open(ROOT + '/.work_route_20261205/copy_b01_conn_promoted.svg',
                       encoding='utf-8', errors='replace').read()
        except Exception as e:
            rec['svg_err'] = str(e)
        rec['svg'] = {'rc': rc2, 'counts': {tok: svg.count(tok) for tok in
                                            ('ARGMAX_START', 'ARGMAX_DONE', 'RESULT_VALID')}}
        P.log('svg %s' % rec['svg'])
        save_rec(rec)
        ok = (not mismatch and len(jcomps) == 1 and len(got) == 64 and not still_named
              and (v or {}).get('netVisible') == 64 and rec['svg']['counts'].get('ARGMAX_START') == 1)
        return 0 if ok else 5
    finally:
        _stop.set()


if __name__ == '__main__':
    with eda_lock(timeout=3600, tag='promote-wire-label'):
        raise SystemExit(main())
