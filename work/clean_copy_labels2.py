#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""分阶段删除多余端点标签并逐阶段复数（定位反弹点）。持久标准：关页重开后仍剩 64。"""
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

OUT = '.work_route_20261205/clean_copy_labels2_20261213.json'
NEW_PROJ = '5218875c427a46369f7d4bcb0aa34f82'
PAGE = '0929d67f8e9eb887'
TAB = PAGE + '@' + NEW_PROJ
_stop = threading.Event()


def _hb():
    while not _stop.wait(45):
        try:
            heartbeat()
        except Exception:
            pass


def net_name_attrs(w):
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
    names, victim = [], []
    for a in pp.get('attributes') or []:
        if a.get('Key') == 'Name' and a.get('Value') not in ('', '={Manufacturer Part}'):
            names.append(a)
            if a.get('ParentPrimitiveId') in wires and (a.get('X'), a.get('Y')) in ends:
                victim.append(a['primitiveId'])
    return names, victim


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
        names, victim = net_name_attrs(w)
        rec['stages']['before'] = {'net_attrs': len(names), 'victim': len(victim)}
        P.log('before: net_attrs=%d victim=%d' % (len(names), len(victim)))
        if len(names) == 64:
            P.log('已是单层，无需删除')
            rec['done'] = 'already-single'
            json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            return 0
        if len(victim) != 64:
            rec['error'] = 'victim!=64 abort'
            json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            return 4
        rc, so = P.cli(['sch', 'prim-delete', '--window', w, '--no-cascade',
                        '--ids', ','.join(victim)], 600)
        rec['stages']['delete_cli'] = {'rc': rc, 'tail': so[-400:]}
        P.log('prim-delete rc=%d' % rc)
        names2, victim2 = net_name_attrs(w)
        rec['stages']['after_delete'] = {'net_attrs': len(names2), 'victim_left': len(victim2)}
        P.log('after_delete: net_attrs=%d' % len(names2))
        if len(names2) != 64:
            # 兜底：同一原语 API 的 Attribute.delete（render_group 同款）
            ids = victim2 or victim
            code = ('var ids=%s; await eda.sch_PrimitiveAttribute.delete(ids);'
                    'return String(ids.length);' % json.dumps(ids))
            v = P.exec_val(w, code, timeout=300)
            rec['stages']['api_delete'] = {'sent': len(ids), 'ret': v}
            P.log('api delete sent=%d ret=%s' % (len(ids), v))
            names3, victim3 = net_name_attrs(w)
            rec['stages']['after_api_delete'] = {'net_attrs': len(names3),
                                                 'victim_left': len(victim3)}
            P.log('after_api_delete: net_attrs=%d' % len(names3))
        rc, so = P.cli(['sch', 'save', '--window', w], 300)
        rec['stages']['save'] = {'rc': rc, 'saved_true': '"saved": true' in so}
        P.log('save rc=%d saved=%s' % (rc, rec['stages']['save']['saved_true']))
        names4, _ = net_name_attrs(w)
        rec['stages']['after_save'] = {'net_attrs': len(names4)}
        P.log('after_save: net_attrs=%d' % len(names4))
        # 关页重开，排除缓存
        code = ('try { await eda.dmt_EditorControl.closeDocument("%s"); } catch(e) {}'
                'await new Promise(function(r){setTimeout(r,1500);});'
                'const t = await eda.dmt_EditorControl.openDocument("%s");'
                'await new Promise(function(r){setTimeout(r,1500);});'
                'const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();'
                'return JSON.stringify({tab:String(t), t:doc&&doc.documentType});'
                % (TAB, PAGE))
        v = P.exec_val(w, code, timeout=300)
        rec['stages']['reopen'] = v
        P.log('reopen %s' % v)
        names5, victim5 = net_name_attrs(w)
        rec['stages']['after_reopen'] = {'net_attrs': len(names5), 'victim_left': len(victim5)}
        P.log('after_reopen: net_attrs=%d' % len(names5))
        json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return 0 if len(names5) == 64 else 5
    finally:
        _stop.set()


if __name__ == '__main__':
    with eda_lock(timeout=1800, tag='clean-copy-labels2'):
        raise SystemExit(main())
