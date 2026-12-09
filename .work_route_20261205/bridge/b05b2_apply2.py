#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B05b2 1383簇尾段回滚+南绕新路（一次性，持edalock串行）：
精确删压U5030.11的尾段 305df606/fc70dc8c/f7e3bb40/7ee4c3d9/799e7e26 与孔 e59438a5；
新画 L16 (1390,710)->(1390,640)->(1420,640)->(1420,510) 入L16主条目entry25。
写后save+pour-rebuild×2+原生DRC复验并落盘。
"""
import json, os, sys, time
ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)

DEL_LINES = ['305df606f58950a6', 'fc70dc8c83bc4e5d', 'f7e3bb40033f5fb7', '7ee4c3d9', '799e7e26']
DEL_VIAS = ['e59438a542bbc73a']
LINES = [
    (16, 1390.0, 710.0, 1390.0, 640.0),
    (16, 1390.0, 640.0, 1420.0, 640.0),
    (16, 1420.0, 640.0, 1420.0, 510.0),
]

board = 'B05A_POOL1_b2'
rec = {'board': board, 'deleted_lines': [], 'deleted_vias': [], 'written': [], 'failed': []}
with eda_lock(timeout=7200, tag='b05b2-bridge2'):
    proj, pcb = PF.resolve(board)
    win = PF.window()
    base = ['--doc', pcb, '--project', proj, '--window', win]
    rc, so = PF.call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                      '--skip-version-check', '--window', win], 900)
    log('project open rc=%d' % rc)
    n = PF.ready(base, pcb, proj, win)
    if not n:
        rec['error'] = '文档未就绪'
        json.dump(rec, open('.work_route_20261205/bridge/B05A_POOL1_b2_apply2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(json.dumps(rec, ensure_ascii=False)[:1500]); sys.exit(1)
    log('就绪（%d 个器件）' % n)
    d0 = PF.drc_run(base)
    c0 = ((d0.get('result') or {}).get('counts') if isinstance(d0.get('result'), dict) else None) or (d0.get('counts') if isinstance(d0, dict) else None) or {}
    rec['before_counts'] = c0
    log('写前 DRC counts=%s' % c0)
    for did in DEL_LINES:
        code = "await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';" % did
        rc, so = PF.call(['debug', 'exec', '--window', win, '--code', code], 600)
        rec['deleted_lines'].append({'id': did, 'rc': rc})
        log('del line %s rc=%d' % (did[:8], rc))
    for did in DEL_VIAS:
        code = "await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';" % did
        rc, so = PF.call(['debug', 'exec', '--window', win, '--code', code], 600)
        rec['deleted_vias'].append({'id': did, 'rc': rc})
        log('del via %s rc=%d' % (did[:8], rc))
    for (lay, x1, y1, x2, y2) in LINES:
        rc, so = PF.call(['pcb', 'track', '--x1', '%.2f' % x1, '--y1', '%.2f' % y1,
                          '--x2', '%.2f' % x2, '--y2', '%.2f' % y2,
                          '--layer', str(lay), '--net', '+5V', '--width', '6'] + base, 600)
        if rc == 0:
            rec['written'].append({'layer': lay, 'x1': x1, 'y1': y1, 'x2': x2, 'y2': y2})
            log(' track OK L%s (%s,%s)->(%s,%s)' % (lay, x1, y1, x2, y2))
        else:
            rec['failed'].append({'line': [lay, x1, y1, x2, y2], 'tail': (so or '')[-200:]})
            log(' track 失败: %s' % (so or '')[-160:].replace('\n', ' '))
    if rec['failed']:
        rec['error'] = '有新段没写进去'
    elif not PF.save_ok(base):
        rec['error'] = 'save 失败'
    else:
        log('save OK，pour-rebuild x2…')
        for i in range(2):
            rc, so = PF.call(['pcb', 'pour-rebuild'] + base, 2400)
            log(' pour-rebuild#%d rc=%d' % (i + 1, rc))
            if not PF.save_ok(base):
                rec['error'] = 'pour后save失败第%d轮' % (i + 1); break
    if 'error' not in rec:
        d1 = PF.drc_run(base)
        res = d1.get('result') if isinstance(d1, dict) else None
        counts = (res.get('counts') if isinstance(res, dict) else None) or (d1.get('counts') if isinstance(d1, dict) else None) or {}
        rec['after_counts'] = counts
        rec['after_passed'] = d1.get('passed') if isinstance(d1, dict) else None
        rec['conn_nets'] = PF.conn_nets(d1)
        if isinstance(d1, dict): rec['violations'] = d1.get('violations') or []
        log('== 写后 DRC counts=%s passed=%s' % (counts, rec['after_passed']))
json.dump(rec, open('.work_route_20261205/bridge/B05A_POOL1_b2_apply2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('DONE', rec.get('after_counts'), 'passed=', rec.get('after_passed'), 'err=', rec.get('error'))
