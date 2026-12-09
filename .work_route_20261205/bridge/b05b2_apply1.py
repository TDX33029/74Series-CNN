#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B05b2 两簇桥上板（一次性）：删92d65c74dd04dd10(1143簇判未连L2竖线)，
1143簇换L2横线+新孔(1110,650)到L16主条目；1383簇加L16绕行桥+新孔(1410,760)。
持edalock串行；写后save+pour-rebuild×2+原生DRC复验并落盘。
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

DEL_IDS = ['92d65c74dd04dd10']
LINES = [
    # 1143簇新桥
    (2, 1120.0, 751.4, 1110.0, 751.4),
    (2, 1110.0, 751.4, 1110.0, 740.0),
    (2, 1110.0, 740.0, 1110.0, 650.0),
    # 1383簇L16绕行桥
    (16, 1383.0, 718.5, 1390.0, 718.5),
    (16, 1390.0, 718.5, 1390.0, 710.0),
    (16, 1390.0, 710.0, 1420.0, 710.0),
    (16, 1420.0, 710.0, 1420.0, 750.0),
    (16, 1420.0, 750.0, 1410.0, 750.0),
    (16, 1410.0, 750.0, 1410.0, 760.0),
    (16, 1410.0, 760.0, 1400.0, 760.0),
    (16, 1400.0, 760.0, 1400.0, 770.0),
    (16, 1400.0, 770.0, 1390.0, 770.0),
]
VIAS = [(1110.0, 650.0), (1410.0, 760.0)]

board = 'B05A_POOL1_b2'
rec = {'board': board, 'deleted': [], 'written': [], 'failed': []}
with eda_lock(timeout=7200, tag='b05b2-bridge1'):
    proj, pcb = PF.resolve(board)
    win = PF.window()
    base = ['--doc', pcb, '--project', proj, '--window', win]
    rc, so = PF.call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                      '--skip-version-check', '--window', win], 900)
    log('project open rc=%d' % rc)
    n = PF.ready(base, pcb, proj, win)
    if not n:
        rec['error'] = '文档未就绪'
        print(json.dumps(rec, ensure_ascii=False))
        sys.exit(1)
    log('就绪（%d 个器件）' % n)
    d0 = PF.drc_run(base)
    c0 = ((d0.get('result') or {}).get('counts') if isinstance(d0.get('result'), dict) else None) or (d0.get('counts') if isinstance(d0, dict) else None) or {}
    rec['before_counts'] = c0
    log('写前 DRC counts=%s passed=%s' % (c0, d0.get('passed') if isinstance(d0, dict) else None))
    # 精确删线（debug exec，PrimitiveLine.delete 逐个）
    for did in DEL_IDS:
        code = "await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';" % did
        rc, so = PF.call(['debug', 'exec', '--window', win, '--code', code], 600)
        ok = (rc == 0)
        rec['deleted'].append({'id': did, 'rc': rc, 'ok': ok})
        log('delete %s rc=%d %s' % (did[:8], rc, (so or '')[-120:].replace('\n', ' ')))
    for (lay, x1, y1, x2, y2) in LINES:
        rc, so = PF.call(['pcb', 'track', '--x1', '%.2f' % x1, '--y1', '%.2f' % y1,
                          '--x2', '%.2f' % x2, '--y2', '%.2f' % y2,
                          '--layer', str(lay), '--net', '+5V', '--width', '6'] + base, 600)
        if rc == 0:
            rec['written'].append({'layer': lay, 'x1': x1, 'y1': y1, 'x2': x2, 'y2': y2})
            log(' track OK L%s (%s,%s)->(%s,%s)' % (lay, x1, y1, x2, y2))
        else:
            rec['failed'].append({'line': [lay, x1, y1, x2, y2], 'tail': (so or '')[-200:]})
            log(' track 失败 L%s: %s' % (lay, (so or '')[-160:].replace('\n', ' ')))
    for (vx, vy) in VIAS:
        rc, so = PF.call(['pcb', 'via', '--x', '%.2f' % vx, '--y', '%.2f' % vy,
                          '--net', '+5V', '--diameter', str(PF.VIA_D), '--hole', str(PF.VIA_H)] + base, 600)
        if rc == 0:
            rec['written'].append({'via': [vx, vy]})
            log(' via OK (%s,%s)' % (vx, vy))
        else:
            rec['failed'].append({'via': [vx, vy], 'tail': (so or '')[-200:]})
            log(' via 失败 (%s,%s): %s' % (vx, vy, (so or '')[-160:].replace('\n', ' ')))
    if rec['failed'] or not all(d['ok'] for d in rec['deleted']):
        rec['error'] = '有对象未写入/删除失败，中止 pour/DRC 判定（半成品已记录在案）'
        json.dump(rec, open('.work_route_20261205/bridge/B05A_POOL1_b2_apply1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(json.dumps(rec, ensure_ascii=False)[:2000])
        sys.exit(1)
    if not PF.save_ok(base):
        rec['error'] = 'save 失败'
        json.dump(rec, open('.work_route_20261205/bridge/B05A_POOL1_b2_apply1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(json.dumps(rec, ensure_ascii=False)[:2000])
        sys.exit(1)
    log('save OK，pour-rebuild x2…')
    for i in range(2):
        rc, so = PF.call(['pcb', 'pour-rebuild'] + base, 2400)
        log(' pour-rebuild#%d rc=%d' % (i + 1, rc))
        if not PF.save_ok(base):
            rec['error'] = 'pour 后 save 失败（第 %d 轮）' % (i + 1)
            break
    if 'error' not in rec:
        d1 = PF.drc_run(base)
        res = d1.get('result') if isinstance(d1, dict) else None
        counts = (res.get('counts') if isinstance(res, dict) else None) or (d1.get('counts') if isinstance(d1, dict) else None) or {}
        rec['after_counts'] = counts
        rec['after_passed'] = d1.get('passed') if isinstance(d1, dict) else None
        rec['conn_nets'] = PF.conn_nets(d1)
        if isinstance(d1, dict):
            rec['violations'] = d1.get('violations') or []
        log('== 写后 DRC counts=%s passed=%s' % (counts, rec['after_passed']))
json.dump(rec, open('.work_route_20261205/bridge/B05A_POOL1_b2_apply1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('DONE', rec.get('after_counts'), 'passed=', rec.get('after_passed'), 'err=', rec.get('error'))
