#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B08b4 补写8孔（一次性，持edalock）：44段线已落盘、孔未写。
写后 save+pour-rebuild×2+原生DRC复验并落盘。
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

VIAS = [
    ("+5V", 2170.0, 930.0), ("+5V", 2180.0, 1020.0),
    ("GND", 1940.0, 530.0), ("GND", 1960.0, 340.0),
    ("GND", 2110.0, 750.0), ("GND", 2220.0, 640.0),
    ("GND", 2360.0, 640.0), ("GND", 2160.0, 1330.0),
]
board = 'B08A_FC1_b4'
rec = {'board': board, 'written_vias': [], 'failed': []}
with eda_lock(timeout=7200, tag='b08b4-bridge-fix'):
    proj, pcb = PF.resolve(board)
    win = PF.window()
    base = ['--doc', pcb, '--project', proj, '--window', win]
    rc, so = PF.call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                      '--skip-version-check', '--window', win], 900)
    log('project open rc=%d' % rc)
    n = PF.ready(base, pcb, proj, win)
    if not n:
        rec['error'] = '文档未就绪'
        json.dump(rec, open('.work_route_20261205/bridge/B08A_FC1_b4_fix1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(json.dumps(rec, ensure_ascii=False)[:1000]); sys.exit(1)
    log('就绪（%d 个器件）' % n)
    d0 = PF.drc_run(base)
    c0 = ((d0.get('result') or {}).get('counts') if isinstance(d0.get('result'), dict) else None) or (d0.get('counts') if isinstance(d0, dict) else None) or {}
    rec['before_counts'] = c0
    log('写前 DRC counts=%s' % c0)
    for (net, vx, vy) in VIAS:
        rc, so = PF.call(['pcb', 'via', '--x', '%.2f' % vx, '--y', '%.2f' % vy,
                          '--net', net, '--diameter', str(PF.VIA_D), '--hole', str(PF.VIA_H)] + base, 600)
        if rc == 0:
            rec['written_vias'].append({'net': net, 'x': vx, 'y': vy})
            log(' via OK %s (%s,%s)' % (net, vx, vy))
        else:
            rec['failed'].append({'net': net, 'x': vx, 'y': vy, 'tail': (so or '')[-200:]})
            log(' via 失败 %s (%s,%s): %s' % (net, vx, vy, (so or '')[-160:].replace('\n', ' ')))
    if rec['failed']:
        rec['error'] = '有孔未写进去'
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
json.dump(rec, open('.work_route_20261205/bridge/B08A_FC1_b4_fix1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('DONE', rec.get('after_counts'), 'passed=', rec.get('after_passed'), 'err=', rec.get('error'))
