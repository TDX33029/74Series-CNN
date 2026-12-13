#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""端点标签清理 v3：先单条测试删除，失败则 ValueVisible=false 隐藏；直读 API 复数验证。"""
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

OUT = '.work_route_20261205/clean_copy_labels3_20261213.json'
NEW_PROJ = '5218875c427a46369f7d4bcb0aa34f82'
PAGE = '0929d67f8e9eb887'
_stop = threading.Event()

RECOUNT_JS = r'''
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
return JSON.stringify({attrIds: aids ? aids.length : -1, netTotal: netTotal, netVisible: netVisible});
'''

TEST_DELETE_JS = r'''
let out = {};
try {
  const id = "__TESTID__";
  const before = await eda.sch_PrimitiveAttribute.get(id);
  out.before = !!before;
  await eda.sch_PrimitiveAttribute.delete(id);
  const after = await eda.sch_PrimitiveAttribute.get(id);
  out.after_singular = !!after;
} catch(e) { out.err_singular = String(e); }
return JSON.stringify(out);
'''

HIDE_JS = r'''
const ids = __IDS__;
let done = 0, errs = [];
for (const id of ids) {
  try {
    const o = await eda.sch_PrimitiveAttribute.get(id);
    if (!o) { errs.push(id + ':gone'); continue; }
    const a = o.toAsync();
    a.setState_ValueVisible(false);
    await a.done();
    done++;
  } catch(e) { errs.push(id + ':' + String(e).slice(0, 80)); }
}
return JSON.stringify({done: done, errs: errs.slice(0, 5)});
'''

DELETE_LOOP_JS = r'''
const ids = __IDS__;
let done = 0, errs = [];
for (const id of ids) {
  try {
    await eda.sch_PrimitiveAttribute.delete(id);
    done++;
  } catch(e) { errs.push(id + ':' + String(e).slice(0, 80)); }
}
return JSON.stringify({done: done, errs: errs.slice(0, 5)});
'''


def _hb():
    while not _stop.wait(45):
        try:
            heartbeat()
        except Exception:
            pass


def victim_ids(w):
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
    vic, total = [], 0
    for a in pp.get('attributes') or []:
        if a.get('Key') == 'Name' and a.get('Value') not in ('', '={Manufacturer Part}'):
            total += 1
            if a.get('ParentPrimitiveId') in wires and (a.get('X'), a.get('Y')) in ends:
                vic.append(a['primitiveId'])
    return total, vic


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
        total, vic = victim_ids(w)
        rec['stages']['before'] = {'net_attrs_cli': total, 'victim': len(vic)}
        P.log('before cli net=%d victim=%d' % (total, len(vic)))
        base = P.exec_val(w, RECOUNT_JS, timeout=300)
        rec['stages']['before_direct'] = base
        P.log('before direct %s' % base)
        if not vic:
            rec['done'] = 'no victims'
            json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            return 0
        # 单条测试删除（用第一个 victim，真删）
        test_id = vic[0]
        tv = P.exec_val(w, TEST_DELETE_JS.replace('__TESTID__', test_id), timeout=120)
        rec['stages']['test_delete'] = {'id': test_id, 'result': tv}
        P.log('test delete %s -> %s' % (test_id, tv))
        deleted_ok = isinstance(tv, dict) and tv.get('before') is True and tv.get('after_singular') is False
        rest = vic[1:] if deleted_ok else vic
        if deleted_ok:
            if rest:
                dv = P.exec_val(w, DELETE_LOOP_JS.replace('__IDS__', json.dumps(rest)), timeout=600)
                rec['stages']['delete_rest'] = dv
                P.log('delete rest -> %s' % dv)
            after = P.exec_val(w, RECOUNT_JS, timeout=300)
            rec['stages']['after_delete_direct'] = after
            P.log('after delete direct %s' % after)
            method = 'delete'
        else:
            hv = P.exec_val(w, HIDE_JS.replace('__IDS__', json.dumps(vic)), timeout=600)
            rec['stages']['hide'] = hv
            P.log('hide -> %s' % hv)
            after = P.exec_val(w, RECOUNT_JS, timeout=300)
            rec['stages']['after_hide_direct'] = after
            P.log('after hide direct %s' % after)
            method = 'hide'
            deleted_ok = isinstance(after, dict) and after.get('netVisible') == 64
        rec['method'] = method
        rc, so = P.cli(['sch', 'save', '--window', w], 300)
        rec['stages']['save'] = {'rc': rc, 'saved_true': '"saved": true' in so}
        P.log('save rc=%d saved=%s' % (rc, rec['stages']['save']['saved_true']))
        final = P.exec_val(w, RECOUNT_JS, timeout=300)
        rec['stages']['final_direct'] = final
        P.log('final direct %s' % final)
        json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        if method == 'delete':
            ok = isinstance(final, dict) and final.get('netTotal') == 64
        else:
            ok = isinstance(final, dict) and final.get('netVisible') == 64
        return 0 if ok else 5
    finally:
        _stop.set()


if __name__ == '__main__':
    with eda_lock(timeout=1800, tag='clean-copy-labels3'):
        raise SystemExit(main())
