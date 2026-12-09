#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B08b3 第三轮收尾（一次性，持edalock）：
删 +5V阶梯竖线 b48b6a79bae1c896（终点(990,180)压+VLED孔9f36b905且未连）；
删双孔中 (2070,350) d1c6ce48（与(2060,350)中心距10,边距0）；
画 L15桥：(880,290)->(880,440)->(600,440) 接阶梯西侧竖段(880,290)入L15主条目；
补线 L2 (870,110)->(870,150) 接孔7092c80f到L2主条目；新孔 (880,280)。
写后 save+pour-rebuild×2+原生DRC复验并落盘。
"""
import json, os, sys, time, shutil
ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import power_finish as PF
from edalock import eda_lock

def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)

DEL_LINES = ['b48b6a79bae1c896']
DEL_VIAS = ['d1c6ce4809fae9b1']
LINES = [
    ('+5V', 15, 880.0, 290.0, 880.0, 440.0),
    ('+5V', 15, 880.0, 440.0, 600.0, 440.0),
    ('+5V', 2, 870.0, 110.0, 870.0, 150.0),
]
VIAS = [('+5V', 880.0, 280.0), ('+5V', 880.0, 440.0)]

board = 'B08A_FC1_b3'
rec = {'board': board, 'deleted_lines': [], 'deleted_vias': [], 'written': [], 'failed': []}
with eda_lock(timeout=7200, tag='b08b3-bridge-fix2'):
    proj, pcb = PF.resolve(board)
    win = PF.window()
    base = ['--doc', pcb, '--project', proj, '--window', win]
    rc, so = PF.call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                      '--skip-version-check', '--window', win], 900)
    log('project open rc=%d' % rc)
    n = PF.ready(base, pcb, proj, win)
    if not n:
        rec['error'] = '文档未就绪'
        json.dump(rec, open('.work_route_20261205/bridge/B08A_FC1_b3_fix2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(json.dumps(rec, ensure_ascii=False)[:1000]); sys.exit(1)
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
    for (net, lay, x1, y1, x2, y2) in LINES:
        rc, so = PF.call(['pcb', 'track', '--x1', '%.2f' % x1, '--y1', '%.2f' % y1,
                          '--x2', '%.2f' % x2, '--y2', '%.2f' % y2,
                          '--layer', str(lay), '--net', net, '--width', '6'] + base, 600)
        if rc == 0:
            rec['written'].append({'net': net, 'layer': lay, 'x1': x1, 'y1': y1, 'x2': x2, 'y2': y2})
            log(' track OK %s L%s (%s,%s)->(%s,%s)' % (net, lay, x1, y1, x2, y2))
        else:
            rec['failed'].append({'line': [net, lay, x1, y1, x2, y2], 'tail': (so or '')[-200:]})
            log(' track 失败: %s' % (so or '')[-160:].replace('\n', ' '))
    for (net, vx, vy) in VIAS:
        rc, so = PF.call(['pcb', 'via', '--x', '%.2f' % vx, '--y', '%.2f' % vy,
                          '--net', net, '--diameter', str(PF.VIA_D), '--hole', str(PF.VIA_H)] + base, 600)
        if rc == 0:
            rec['written'].append({'via': [net, vx, vy]})
            log(' via OK %s (%s,%s)' % (net, vx, vy))
        else:
            rec['failed'].append({'via': [net, vx, vy], 'tail': (so or '')[-200:]})
            log(' via 失败: %s' % (so or '')[-160:].replace('\n', ' '))
    if rec['failed'] or any(d['rc'] != 0 for d in rec['deleted_lines'] + rec['deleted_vias']):
        rec['error'] = '有对象未完成'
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
    try:
        snap = PF.snapshot(base)
        ts = time.strftime('%Y%m%d_%H%M%S')
        fn = '.work_route_20261205/bridge/%s_snap_now.json' % board
        bak = '.work_route_20261205/dumps_now/%s.json.bak_bridge_%s' % (board, ts)
        json.dump(snap, open(fn, 'w', encoding='utf-8'), ensure_ascii=False)
        shutil.copy('.work_route_20261205/dumps_now/%s.json' % board, bak)
        shutil.copy(fn, '.work_route_20261205/dumps_now/%s.json' % board)
        rec['dump_updated'] = True
    except Exception as e:
        rec['dump_error'] = str(e)
json.dump(rec, open('.work_route_20261205/bridge/B08A_FC1_b3_fix2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('DONE', rec.get('after_counts'), 'passed=', rec.get('after_passed'), 'err=', rec.get('error'))
