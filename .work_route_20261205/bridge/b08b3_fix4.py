#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B08b3 第五轮收尾（一次性，持edalock）：
fix3 删死铜后原生只剩 2 处未连：小孔 7092c80f(870,110) 与阶梯线 aab50f10 头 (990,220)。
逐段 exact_clr 已核合法：
 A 桥：L1 阶梯 (990,220)->(920,220)->(920,230)->(910,230)->(910,240)->(560,240)->(560,380)->(500,380)->(500,390)，
      孔 (500,390) 下 L17，L17 (500,390)->(500,170)，孔 (500,170) 下 L16，L16 stub (500,170)->(460,170) 入铜(34,含J3.5/7,J4.6/8,U9041.16)。
 B 桥：孔 (870,110) 本已是 +5V 孔，L16 (870,110)->(800,110) 入铜(34，同上，落在 J4.8(818,95.2) 焊盘环内)。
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

board = 'B08A_FC1_b3'
LINES = [
    ('+5V', 1, 990.0, 220.0, 920.0, 220.0),
    ('+5V', 1, 920.0, 220.0, 920.0, 230.0),
    ('+5V', 1, 920.0, 230.0, 910.0, 230.0),
    ('+5V', 1, 910.0, 230.0, 910.0, 240.0),
    ('+5V', 1, 910.0, 240.0, 560.0, 240.0),
    ('+5V', 1, 560.0, 240.0, 560.0, 380.0),
    ('+5V', 1, 560.0, 380.0, 500.0, 380.0),
    ('+5V', 1, 500.0, 380.0, 500.0, 390.0),
    ('+5V', 17, 500.0, 390.0, 500.0, 170.0),
    ('+5V', 16, 500.0, 170.0, 460.0, 170.0),
    ('+5V', 16, 870.0, 110.0, 800.0, 110.0),
]
VIAS = [('+5V', 500.0, 390.0), ('+5V', 500.0, 170.0)]

rec = {'board': board, 'written': [], 'failed': []}
with eda_lock(timeout=7200, tag='b08b3-bridge-fix4'):
    proj, pcb = PF.resolve(board)
    win = PF.window()
    base = ['--doc', pcb, '--project', proj, '--window', win]
    rc, so = PF.call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                      '--skip-version-check', '--window', win], 900)
    log('project open rc=%d' % rc)
    n = PF.ready(base, pcb, proj, win)
    if not n:
        rec['error'] = '文档未就绪'
        json.dump(rec, open('.work_route_20261205/bridge/B08A_FC1_b3_fix4.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(json.dumps(rec, ensure_ascii=False)[:1000]); sys.exit(1)
    log('就绪（%d 个器件）' % n)
    d0 = PF.drc_run(base)
    c0 = ((d0.get('result') or {}).get('counts') if isinstance(d0.get('result'), dict) else None) or (d0.get('counts') if isinstance(d0, dict) else None) or {}
    rec['before_counts'] = c0
    log('写前 DRC counts=%s' % c0)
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
    if rec['failed']:
        rec['error'] = '有对象未完成，中止 pour/DRC'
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
json.dump(rec, open('.work_route_20261205/bridge/B08A_FC1_b3_fix4.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('DONE', rec.get('after_counts'), 'passed=', rec.get('after_passed'), 'err=', rec.get('error'))
