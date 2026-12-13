#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把 26 块板的 64p 连接器全部导入 74CNN-BRD-CONN 的 Board2 原理图（2026-12-13）。

组织：一页一板，页名=源板卡名（归属可分、页序可排）。位号：15 块保留原位号；
B04R 的 11 块原位号都是 J1（同页/同工程会冲突），改用 J20401..J20411（映射落盘）。
画法沿用 B01 已验证式：同器件 @(375,600) 放件，逐脚无名短桩线 + 端点 net_label，
网名按每行奇/偶水平交换；源板无网的脚（B04R 尾部未连脚）不画线不加标签。
每板建完即 sch save；最后关页重开总验（合并网表逐脚 + 每页可见网名计数）。
中断可重跑：已建页/已放器件/已画桩线按实测列表跳过。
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

OUT = '.work_route_20261205/import_all_conns_20261213.json'
NEW_PROJ = '5218875c427a46369f7d4bcb0aa34f82'
BOARD2_SCH = '34935b5642fc0c34'
LIB = '0819f05c4eef4c71ace90d822a990e87'
DEV = '3e4ee5c25edc40398db21a166f54374a'
B01_PAGE = '0929d67f8e9eb887'
_stop = threading.Event()

TARGETS = [
    ('B01_SUPERVISOR', 'J20001'),
    ('B02_TIMING', 'J20101'),
] + [('B03-%d_MEMORY' % i, 'J2020%d' % i) for i in range(1, 9)] + \
    [('B04R_CONV1-%d' % i, 'J204%02d' % i) for i in range(1, 12)] + [
    ('B11-1_BUSFAB', 'J21001'), ('B11-2_BUSFAB', 'J21002'),
    ('B12-1_HOSTIO', 'J21101'), ('B12-2_HOSTIO', 'J21102'), ('B12-3_HOSTIO', 'J21103'),
]

FINAL_JS = r'''
const pages = __PAGES__;
const counts = {};
for (const pg of pages) {
  try { await eda.dmt_EditorControl.closeDocument(pg.tab); } catch(e) {}
  await new Promise(function(r){setTimeout(r,700);});
  const t = await eda.dmt_EditorControl.openDocument(pg.u);
  await new Promise(function(r){setTimeout(r,700);});
  const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
  if (!doc || doc.documentType !== 1) { counts[pg.n] = {err: 'not sch'}; continue; }
  const aids = await eda.sch_PrimitiveAttribute.getAllPrimitiveId();
  let vis = 0;
  for (const id of aids) {
    try {
      const o = await eda.sch_PrimitiveAttribute.get(id);
      if (!o) continue;
      if (o.getState_Key && o.getState_Key() === 'Name') {
        const v = o.getState_Value ? o.getState_Value() : '';
        if (v !== '' && v !== '={Manufacturer Part}' && o.getState_ValueVisible && o.getState_ValueVisible()) vis++;
      }
    } catch(e) {}
  }
  counts[pg.n] = {visible: vis};
}
const doc0 = await eda.dmt_SelectControl.getCurrentDocumentInfo();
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
return JSON.stringify({counts: counts, comps: comps, byRef: byRef});
'''


def _hb():
    while not _stop.wait(45):
        try:
            heartbeat()
        except Exception:
            pass


def swapped(orig_nets):
    expect = {}
    for r in range(1, 33):
        o, e = str(2 * r - 1), str(2 * r)
        if orig_nets.get(e) is not None:
            expect[o] = orig_nets[e]
        if orig_nets.get(o) is not None:
            expect[e] = orig_nets[o]
    return expect


def quick_pages(w):
    """Board2 的页列表（name->uuid）。工程已在前台时单发即可，空则短轮询。"""
    code = ('var b=await eda.dmt_Board.getAllBoardsInfo();'
            'return JSON.stringify(b.map(function(x){return {name:x.name,'
            ' sch:x.schematic&&x.schematic.uuid, pcb:x.pcb&&x.pcb.uuid,'
            ' pages:(x.schematic&&x.schematic.page||[]).map(function(p){return {n:p.name,u:p.uuid};})};}));')
    for i in range(8):
        v = P.exec_val(w, code, timeout=180)
        if isinstance(v, list):
            for b in v:
                if b.get('name') == 'Board2':
                    return {p['n']: p['u'] for p in b.get('pages') or []}
        time.sleep(4)
    return {}


def list_comp(w, des):
    """活动页一次读：器件+引脚+原语（wires/attrs）。返回 (comp, pp)。"""
    rc, so = P.cli(['sch', 'list', '--window', w, '--include-pins', '--include-page-primitives'], 600)
    d = P.jl(so) or {}
    res = d.get('result') or {}
    comp = None
    for c in res.get('components') or []:
        if isinstance(c, dict) and c.get('designator') == des:
            comp = c
            break
    return comp, (res.get('pagePrimitives') or {}), rc


def wire_line_set(pp):
    s = set()
    for x in pp.get('wires') or []:
        L = x.get('Line') or []
        if len(L) >= 4:
            s.add(tuple(sorted([(L[0], L[1]), (L[2], L[3])])))
    return s


def main():
    t = threading.Thread(target=_hb, daemon=True)
    t.start()
    rec = {'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'boards': {}}
    try:
        ov = json.load(open('.work_route_20261205/conn_overview_20261213.json', encoding='utf-8'))
        orig_map = {}
        for p in ov['projects'].values():
            for b in p.get('boards') or []:
                if b.get('j_components'):
                    orig_map[b['board']] = b['j_components'][0]
        w = P.find_window()
        if not w:
            return 2
        if not P.open_project(w, NEW_PROJ):
            return 3
        P.log('前台 %s' % P.current_project(w))
        pages = quick_pages(w)
        rec['pages_initial'] = dict(pages)
        P.log('初始页 %s' % pages)
        # B01 页改名（P1 -> B01_SUPERVISOR）
        if 'B01_SUPERVISOR' not in pages and B01_PAGE in pages.values():
            rc, so = P.cli(['sch', 'page-rename', '--window', w, '--page', B01_PAGE,
                            '--name', 'B01_SUPERVISOR'], 300)
            P.log('rename P1->B01_SUPERVISOR rc=%d' % rc)
            pages = quick_pages(w)
        expect_all = {}
        for board, des in TARGETS:
            brec = {'board': board, 'new_designator': des,
                    'orig_designator': orig_map[board]['ref'],
                    'footprint': orig_map[board]['footprint'],
                    'parttype': orig_map[board]['parttype']}
            rec['boards'][board] = brec
            orig_nets = orig_map[board]['pin_nets']
            expect = swapped(orig_nets)
            expect_all[des] = expect
            brec['expected_connected'] = len(expect)
            # --- 页 ---
            pages = quick_pages(w)
            pu = pages.get(board)
            if pu is None:
                rc, so = P.cli(['sch', 'page-new', '--window', w, '--schematic', BOARD2_SCH], 600)
                brec['page_new_rc'] = rc
                before = set(pages.values())
                for _ in range(10):
                    pages = quick_pages(w)
                    newp = [u for u in pages.values() if u not in before]
                    if newp:
                        pu = newp[0]
                        break
                    time.sleep(3)
                if pu is None:
                    brec['error'] = 'page-new uuid unresolved'
                    P.log('!! %s 建页后找不到新页 uuid' % board)
                    json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
                    continue
                rc, so = P.cli(['sch', 'page-rename', '--window', w, '--page', pu,
                                '--name', board], 300)
                brec['page_rename_rc'] = rc
                P.log('%s 建页并改名 rc=%d uuid=%s' % (board, rc, pu))
            brec['page_uuid'] = pu
            r = P.open_first_sch_page(w, pu)
            if not (isinstance(r, dict) and r.get('t') == 1):
                brec['error'] = 'open page failed %s' % r
                P.log('!! %s 打开页失败 %s' % (board, r))
                json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
                continue
            # --- 器件 ---
            comp, pp, rc = list_comp(w, des)
            if comp is None:
                rc, so = P.cli(['sch', 'place', '--window', w, '--lib', LIB, '--uuid', DEV,
                                '--x', '375', '--y', '600', '--rotation', '0',
                                '--designator', des], 300)
                brec['place_rc'] = rc
                P.log('%s place %s rc=%d' % (board, des, rc))
                comp, pp, rc = list_comp(w, des)
            if comp is None:
                brec['error'] = 'component not found after place'
                json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
                continue
            pins = comp.get('pins') or []
            brec['pins_readback'] = len(pins)
            if len(pins) != 64:
                brec['error'] = 'pins=%d' % len(pins)
                json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
                continue
            by_num = {str(p['pinNumber']): p for p in pins}
            lines_now = wire_line_set(pp)
            done, failed = [], []
            for n in range(1, 65):
                net = expect.get(str(n))
                if net is None:
                    continue
                p = by_num.get(str(n))
                if not p:
                    failed.append([n, 'pin missing'])
                    continue
                ex = p['x'] - 30 if p.get('rotation') == 180 else p['x'] + 30
                key = tuple(sorted([(p['x'], p['y']), (ex, p['y'])]))
                if key in lines_now:
                    done.append(n)
                    continue
                rc1, _ = P.cli(['sch', 'wire', '--window', w,
                                '--points', '[[%s,%s],[%s,%s]]' % (p['x'], p['y'], ex, p['y'])], 180)
                rc2, _ = P.cli(['sch', 'netflag', '--window', w, '--kind', 'net_label',
                                '--net', net, '--x', str(ex), '--y', str(p['y'])], 180)
                if rc1 == 0 and rc2 == 0:
                    done.append(n)
                    lines_now.add(key)
                else:
                    failed.append([n, 'wire=%d label=%d' % (rc1, rc2)])
            brec['wired_pins'] = done
            brec['failed_pins'] = failed
            rc, so = P.cli(['sch', 'save', '--window', w], 300)
            brec['save'] = {'rc': rc, 'saved_true': '"saved": true' in so}
            P.log('%-18s des=%s 期望连=%d 已画=%d 失败=%s save=%s'
                  % (board, des, len(expect), len(done), failed, brec['save']['saved_true']))
            json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        # --- 总验（关页重开计数 + 合并网表逐脚） ---
        pages = quick_pages(w)
        rec['pages_final'] = dict(pages)
        plist = [{'n': name, 'u': pu, 'tab': pu + '@' + NEW_PROJ}
                 for name, pu in pages.items()]
        plist.sort(key=lambda z: [t[0] for t in TARGETS].index(z['n'])
                   if z['n'] in [t[0] for t in TARGETS] else 99)
        v = P.exec_val(w, FINAL_JS.replace('__PAGES__', json.dumps(plist)), timeout=900)
        rec['final_raw_counts'] = (v or {}).get('counts')
        by_ref = (v or {}).get('byRef') or {}
        comps_j = [c for c in (v or {}).get('comps') or [] if str(c.get('ref', '')).startswith('J')]
        rec['final_jcomps'] = comps_j
        all_mismatch = []
        for board, des in TARGETS:
            expect = expect_all[des]
            got = by_ref.get(des) or {}
            mm = []
            for n in range(1, 65):
                e = expect.get(str(n))
                g = got.get(str(n))
                if e is not None:
                    if g != e:
                        mm.append([n, e, g])
                else:
                    if g is not None and not str(g).startswith('UNCONNECTED'):
                        mm.append([n, None, g])
            cnt = ((v or {}).get('counts') or {}).get(board) or {}
            rec['boards'][board]['final_mismatch'] = mm
            rec['boards'][board]['final_visible_count'] = cnt.get('visible')
            if mm or cnt.get('visible') != len(expect):
                all_mismatch.append(board)
            P.log('FINAL %-18s des=%s mismatches=%d visible=%s expect=%d'
                  % (board, des, len(mm), cnt.get('visible'), len(expect)))
        rec['final_jcomp_count'] = len(comps_j)
        rec['expect_all'] = expect_all
        save_rec(rec)
        P.log('DONE exceptions=%s Jcomps=%d' % (all_mismatch, len(comps_j)))
        return 0 if (not all_mismatch and len(comps_j) == 26) else 5
    finally:
        _stop.set()


def save_rec(rec):
    json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    with eda_lock(timeout=3600, tag='import-all-conns'):
        raise SystemExit(main())
