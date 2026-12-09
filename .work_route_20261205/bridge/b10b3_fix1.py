#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B10b3 阶梯重复孔回滚（一次性，持edalock）：删同层线上的冗余换层孔5个，
只删孔不动线（连通性不依赖这些孔：拐点均在同一L18/L15线段上）。
删后 save+pour-rebuild×2+原生DRC复验并落盘。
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

DEL_VIAS = ['039648c91cfb0f6a', 'de4267c3cec8205d', '6e22db077e18f021', 'f48b643cc1a185e0', '01828e2bbce2da65']
board = 'B10A_ARGMAX_b3'
rec = {'board': board, 'deleted_vias': [], 'failed': []}
with eda_lock(timeout=7200, tag='b10b3-bridge2'):
    proj, pcb = PF.resolve(board)
    win = PF.window()
    base = ['--doc', pcb, '--project', proj, '--window', win]
    rc, so = PF.call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                      '--skip-version-check', '--window', win], 900)
    log('project open rc=%d' % rc)
    n = PF.ready(base, pcb, proj, win)
    if not n:
        rec['error'] = '文档未就绪'
        json.dump(rec, open('.work_route_20261205/bridge/B10A_ARGMAX_b3_fix1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(json.dumps(rec, ensure_ascii=False)[:1000]); sys.exit(1)
    log('就绪（%d 个器件）' % n)
    d0 = PF.drc_run(base)
    c0 = ((d0.get('result') or {}).get('counts') if isinstance(d0.get('result'), dict) else None) or (d0.get('counts') if isinstance(d0, dict) else None) or {}
    rec['before_counts'] = c0
    log('写前 DRC counts=%s' % c0)
    for did in DEL_VIAS:
        code = "await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';" % did
        rc, so = PF.call(['debug', 'exec', '--window', win, '--code', code], 600)
        rec['deleted_vias'].append({'id': did, 'rc': rc})
        log('del via %s rc=%d' % (did[:8], rc))
        if rc != 0:
            rec['failed'].append(did)
    if rec['failed']:
        rec['error'] = '有孔未删掉'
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
json.dump(rec, open('.work_route_20261205/bridge/B10A_ARGMAX_b3_fix1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('DONE', rec.get('after_counts'), 'passed=', rec.get('after_passed'), 'err=', rec.get('error'))
