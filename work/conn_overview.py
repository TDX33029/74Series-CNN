#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""26 块板 64p 连接器概览 v2（2026-12-13，只读）。

v1 失败原因（实测）：getAllBoardsInfo 的工程树异步加载，6 次轮询会拿到空表或半截表
（K182）。v2：目标名单取上轮 probe 已确认的 26 块板（probe_boards_20261213.json，
用户已确认正确），板列表轮询到连续两次「数量+名单」稳定才采用。
每块板：打开首张原理图页 -> getNetlistFile("nl","Protel2") -> EDA 内解析，只回传 J 件摘要。
判据：J 件恰好 1 个且封装含 64P。全程持 edalock + 心跳，全部子调用硬超时。
产物 .work_route_20261205/conn_overview_20261213.json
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

OUT = '.work_route_20261205/conn_overview_20261213.json'
PROBE = '.work_route_20261205/probe_boards_20261213.json'
JS = r'''
const tab = await eda.dmt_EditorControl.openDocument("__PAGE__");
await new Promise(function(r){setTimeout(r,1200);});
const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();
if (!doc || doc.documentType !== 1) {
  return JSON.stringify({err: "not schematic: type=" + (doc && doc.documentType)});
}
const f = await eda.sch_ManufactureData.getNetlistFile("nl", "Protel2");
const rawText = await f.text();
const text = rawText.replace(/\r\n/g, "\n").replace(/\r/g, "\n");
const comps = [];
const re = /\nDESIGNATOR\n([^\n]+)\nFOOTPRINT\n([^\n]*)\nPARTTYPE\n([^\n]*)/g;
let m;
while ((m = re.exec(text)) !== null) {
  comps.push({ref: m[1].trim(), fp: m[2].trim(), pt: m[3].trim()});
}
const lines = text.split("\n");
const byRef = {};
let netSections = 0;
let i = 0;
while (i < lines.length) {
  if (lines[i].trim() === "(") {
    netSections++;
    i++;
    const name = (lines[i] || "").trim();
    i++;
    while (i < lines.length && lines[i].trim() !== ")") {
      const parts = lines[i].trim().split(/\s+/);
      if (parts.length >= 2 && parts[0].charAt(0) === "J") {
        const k = parts[0].lastIndexOf("-");
        if (k > 0) {
          const ref = parts[0].slice(0, k), pin = parts[0].slice(k + 1);
          (byRef[ref] = byRef[ref] || []).push({pin: pin, net: name});
        }
      }
      i++;
    }
    i++;
  } else {
    i++;
  }
}
return JSON.stringify({comps: comps, byRef: byRef, netSections: netSections, textLen: text.length});
'''
_stop = threading.Event()


def _hb():
    while not _stop.wait(45):
        try:
            heartbeat()
        except Exception:
            pass


def boards_stable(w, tries=30):
    """轮询到连续两次名单一致才返回（防半截树）。"""
    code = ('var b=await eda.dmt_Board.getAllBoardsInfo();'
            'return JSON.stringify(b.map(function(x){return {'
            'name:x.name, sch:x.schematic&&x.schematic.uuid,'
            'pcb:x.pcb&&x.pcb.uuid,'
            'pages:(x.schematic&&x.schematic.page||[]).map(function(p){'
            'return {n:p.name,u:p.uuid};})} }));')
    last_names, last = None, []
    stable = 0
    for i in range(tries):
        try:
            v = P.exec_val(w, code, timeout=180)
        except Exception as e:
            P.log('  boards_info 异常 %s' % str(e)[:120])
            v = []
        boards = v if isinstance(v, list) else []
        names = sorted(b.get('name') for b in boards)
        P.log('  boards poll %d/%d count=%d' % (i + 1, tries, len(boards)))
        if names and names == last_names:
            stable += 1
            if stable >= 1:
                return boards, True
        else:
            stable = 0
        last_names, last = names, boards
        time.sleep(5)
    return last, False


def summarize(board, pages, r):
    if not isinstance(r, dict) or r.get('err'):
        return {'board': board, 'pages': pages, 'error': (r or {}).get('err', 'no result'),
                'exactly_one_64p': False}
    comps = r.get('comps') or []
    by_ref = r.get('byRef') or {}
    js = [c for c in comps if str(c.get('ref', '')).startswith('J')]
    out_js = []
    for c in js:
        seen = {}
        for p in by_ref.get(c['ref']) or []:
            seen[str(p.get('pin'))] = p.get('net')
        nums = sorted(int(x) for x in seen if str(x).isdigit())
        out_js.append({'ref': c['ref'], 'footprint': c.get('fp'), 'parttype': c.get('pt'),
                       'connected_pin_count': len(seen), 'connected_pins': nums,
                       'missing_pins_1_64': [n for n in range(1, 65) if n not in nums],
                       'pin_nets': seen})
    return {'board': board, 'pages': pages, 'total_comps': len(comps),
            'net_sections': r.get('netSections'), 'netlist_len': r.get('textLen'),
            'j_components': out_js,
            'exactly_one_64p': len(js) == 1 and '64P' in (js[0].get('fp') or '')}


def main():
    t = threading.Thread(target=_hb, daemon=True)
    t.start()
    probe = json.load(open(PROBE, encoding='utf-8'))
    targets = []  # (uuid, expect_name, [board names])
    for key, p in (probe.get('projects') or {}).items():
        names = [b['board'] for b in (p.get('boards') or [])]
        if names:
            targets.append((p['uuid'], key, names))
    P.log('目标 %d 个工程 %d 块板' % (len(targets), sum(len(x[2]) for x in targets)))
    res = {'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'projects': {}}
    try:
        w = P.find_window()
        if not w:
            P.log('!! 无窗口')
            return 2
        P.log('window %s' % w)
        for uuid, expect, names in targets:
            prec = {'uuid': uuid, 'expect': expect, 'boards': []}
            res['projects'][expect] = prec
            if not P.open_project(w, uuid):
                P.log('!! 工程打不开 %s' % expect)
                prec['error'] = 'open failed'
                continue
            cur = P.current_project(w)
            prec['actual_name'] = cur.get('n')
            boards, stable = boards_stable(w)
            prec['stable'] = stable
            prec['total_boards'] = len(boards)
            prec['all_board_names'] = sorted(b.get('name') for b in boards)
            by_name = {b.get('name'): b for b in boards}
            P.log('工程 %s 稳定板 %d stable=%s' % (cur.get('n'), len(boards), stable))
            for name in names:
                b = by_name.get(name)
                if not b:
                    rec = {'board': name, 'error': 'board not in stable list',
                           'exactly_one_64p': False}
                    prec['boards'].append(rec)
                    P.log('%-18s 缺失（不在稳定列表）' % name)
                    continue
                pages = b.get('pages') or []
                if not pages:
                    rec = {'board': name, 'pages': pages, 'error': 'no pages',
                           'exactly_one_64p': False}
                else:
                    try:
                        r = P.exec_val(w, JS.replace('__PAGE__', pages[0]['u']), timeout=300)
                        rec = summarize(name, pages, r)
                    except Exception as e:
                        rec = {'board': name, 'pages': pages, 'error': str(e)[:300],
                               'exactly_one_64p': False}
                prec['boards'].append(rec)
                js = rec.get('j_components') or []
                desc = '; '.join('%s fp=%s pins=%s' % (j['ref'], j['footprint'],
                                                       j['connected_pin_count']) for j in js)
                P.log('%-18s pages=%d ok64=%s %s %s'
                      % (name, len(pages), rec.get('exactly_one_64p'), desc,
                         rec.get('error') or ''))
                json.dump(res, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        allb = [b for p in res['projects'].values() for b in (p.get('boards') or [])]
        res['summary'] = {'total_boards': len(allb),
                          'exactly_one_64p_boards': sum(1 for b in allb if b.get('exactly_one_64p')),
                          'exceptions': [b['board'] for b in allb if not b.get('exactly_one_64p')]}
        P.log('DONE total=%d ok=%d exceptions=%s'
              % (res['summary']['total_boards'], res['summary']['exactly_one_64p_boards'],
                 res['summary']['exceptions']))
        json.dump(res, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return 0
    finally:
        _stop.set()


if __name__ == '__main__':
    with eda_lock(timeout=3600, tag='conn-overview-v2'):
        raise SystemExit(main())
