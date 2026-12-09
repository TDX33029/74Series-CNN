#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B07b1 修复（一次性，持edalock）：
1) 删整条 +VLED 重叠桥（与 +5V 桥在 L2 上几何完全重合 9 段 + A/B 两簇前置段）与压线孔 0ff9a68b；
2) 替代桥（逐段 exact_clr 已核 []）：
   +VLED stub: L18 (720,520)->(690,520)->(690,530) 入 ent51；
   +VLED stub: L18 (938,115.2)->(920,115.2)->(920,120)->(900,120) 入 ent47（孔89485fc7）；
   +VLED stub: L18 (918,315.7)->(920,315.7)->(920,320)->(880,320) 入 ent49（孔cfc23563）；
   +5V 桥(q7032 stub+640岛+R201+J20601 共用尾段): L15/L1/L2 多层桥至 (800,610) 经孔下 L16 入 ent33/34。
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

board = 'B07A_POOL2_b1'
DEL_LINES = ['79cc9cde', 'ff0fde2e', 'a71cdb81', '9490c266', '99a299fd', '2e01f62d', 'a8511a44',
             '3199fd6f', '8cf9f3d1', '2706a320']
DEL_VIAS = ['0ff9a68b']
LINES = [
    # +VLED stub head (720,520) via 0ff9 deleted -> L18入 ent51
    ('+VLED', 18, 720.0, 520.0, 690.0, 520.0),
    ('+VLED', 18, 690.0, 520.0, 690.0, 530.0),
    # +VLED 938-head
    ('+VLED', 18, 938.0, 115.2, 920.0, 115.2),
    ('+VLED', 18, 920.0, 115.2, 920.0, 120.0),
    ('+VLED', 18, 920.0, 120.0, 900.0, 120.0),
    # +VLED 918-head
    ('+VLED', 18, 918.0, 315.7, 920.0, 315.7),
    ('+VLED', 18, 920.0, 315.7, 920.0, 320.0),
    ('+VLED', 18, 920.0, 320.0, 880.0, 320.0),
]
# +5V chain: 640岛 head 已经在 via (640,520); 从那里出发 (共尾)
CHAIN_5V = [
    ('+5V', 15, 640.0, 520.0, 640.0, 530.0),
    ('+5V', 15, 640.0, 530.0, 650.0, 530.0),
    ('+5V', 15, 650.0, 530.0, 650.0, 560.0),
    ('+5V', 15, 650.0, 560.0, 690.0, 560.0),
    ('+5V', 1, 690.0, 560.0, 690.0, 540.0),
    ('+5V', 1, 690.0, 540.0, 780.0, 540.0),
    ('+5V', 1, 780.0, 540.0, 780.0, 550.0),
    ('+5V', 1, 780.0, 550.0, 790.0, 550.0),
    ('+5V', 1, 790.0, 550.0, 790.0, 560.0),
    ('+5V', 1, 790.0, 560.0, 800.0, 560.0),
    ('+5V', 1, 800.0, 560.0, 800.0, 610.0),
    # R201.1 branch (461.5,572)
    ('+5V', 2, 461.46, 572.0, 460.0, 572.0),
    ('+5V', 2, 460.0, 572.0, 460.0, 610.0),
    ('+5V', 2, 460.0, 610.0, 650.0, 610.0),
    ('+5V', 15, 650.0, 610.0, 650.0, 600.0),
    ('+5V', 15, 650.0, 600.0, 660.0, 600.0),
    ('+5V', 15, 660.0, 600.0, 660.0, 590.0),
    ('+5V', 15, 660.0, 590.0, 670.0, 590.0),
    ('+5V', 15, 670.0, 590.0, 670.0, 560.0),
    ('+5V', 15, 670.0, 560.0, 690.0, 560.0),
    # J20601.7 long bridge (155,364.2)
    ('+5V', 15, 155.0, 364.2, 155.0, 360.0),
    ('+5V', 15, 155.0, 360.0, 250.0, 360.0),
    ('+5V', 1, 250.0, 360.0, 250.0, 390.0),
    ('+5V', 1, 250.0, 390.0, 550.0, 390.0),
    ('+5V', 2, 550.0, 390.0, 590.0, 390.0),
    ('+5V', 1, 590.0, 390.0, 590.0, 490.0),
    ('+5V', 1, 590.0, 490.0, 600.0, 490.0),
    ('+5V', 1, 600.0, 490.0, 600.0, 500.0),
    ('+5V', 1, 600.0, 500.0, 610.0, 500.0),
    ('+5V', 1, 610.0, 500.0, 610.0, 510.0),
    ('+5V', 1, 610.0, 510.0, 630.0, 510.0),
    ('+5V', 1, 630.0, 510.0, 630.0, 520.0),
    ('+5V', 1, 630.0, 520.0, 640.0, 520.0),
]
LINES += CHAIN_5V
VIAS = [
    ('+5V', 690.0, 560.0), ('+5V', 800.0, 610.0), ('+5V', 650.0, 610.0),
    ('+5V', 250.0, 360.0), ('+5V', 550.0, 390.0), ('+5V', 590.0, 390.0),
]

rec = {'board': board, 'deleted_lines': [], 'deleted_vias': [], 'written': [], 'failed': []}
with eda_lock(timeout=7200, tag='b07b1-bridge-fix1'):
    proj, pcb = PF.resolve(board)
    win = PF.window()
    base = ['--doc', pcb, '--project', proj, '--window', win]
    rc, so = PF.call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                      '--skip-version-check', '--window', win], 900)
    log('project open rc=%d' % rc)
    n = PF.ready(base, pcb, proj, win)
    if not n:
        rec['error'] = '文档未就绪'
        json.dump(rec, open('.work_route_20261205/bridge/B07A_POOL2_b1_fix1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(json.dumps(rec, ensure_ascii=False)[:1000]); sys.exit(1)
    log('就绪（%d 个器件）' % n)
    snap0 = PF.snapshot(base)
    idmap_l = {}
    for l in snap0['copper']['lines']:
        idmap_l[str(l.get('primitiveId'))[:8]] = str(l.get('primitiveId'))
    idmap_v = {}
    for v in snap0['copper']['vias']:
        idmap_v[str(v.get('primitiveId'))[:8]] = str(v.get('primitiveId'))
    missing = [s for s in DEL_LINES if s not in idmap_l] + [s for s in DEL_VIAS if s not in idmap_v]
    if missing:
        rec['error'] = '目标对象不在现场，删除中止：%s' % missing
        log(rec['error'])
        json.dump(rec, open('.work_route_20261205/bridge/B07A_POOL2_b1_fix1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('ABORT', rec['error']); sys.exit(1)
    d0 = PF.drc_run(base)
    c0 = ((d0.get('result') or {}).get('counts') if isinstance(d0.get('result'), dict) else None) or (d0.get('counts') if isinstance(d0, dict) else None) or {}
    rec['before_counts'] = c0
    log('写前 DRC counts=%s' % c0)
    for short in DEL_LINES:
        did = idmap_l[short]
        code = "await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';" % did
        rc, so = PF.call(['debug', 'exec', '--window', win, '--code', code], 600)
        rec['deleted_lines'].append({'id': did, 'rc': rc})
        log('del line %s rc=%d' % (short, rc))
        if rc != 0: rec['failed'].append({'del_line': short, 'rc': rc})
    for short in DEL_VIAS:
        did = idmap_v[short]
        code = "await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';" % did
        rc, so = PF.call(['debug', 'exec', '--window', win, '--code', code], 600)
        rec['deleted_vias'].append({'id': did, 'rc': rc})
        log('del via %s rc=%d' % (short, rc))
        if rc != 0: rec['failed'].append({'del_via': short, 'rc': rc})
    for (net, lay, x1, y1, x2, y2) in LINES:
        rc, so = PF.call(['pcb', 'track', '--x1', '%.2f' % x1, '--y1', '%.2f' % y1,
                          '--x2', '%.2f' % x2, '--y2', '%.2f' % y2,
                          '--layer', str(lay), '--net', net, '--width', '6'] + base, 600)
        if rc == 0:
            rec['written'].append({'net': net, 'layer': lay, 'x1': x1, 'y1': y1, 'x2': x2, 'y2': y2})
        else:
            rec['failed'].append({'line': [net, lay, x1, y1, x2, y2], 'tail': (so or '')[-200:]})
            log(' track 失败 %s L%s (%s,%s)->(%s,%s): %s' % (net, lay, x1, y1, x2, y2, (so or '')[-140:].replace('\n', ' ')))
    for (net, vx, vy) in VIAS:
        rc, so = PF.call(['pcb', 'via', '--x', '%.2f' % vx, '--y', '%.2f' % vy,
                          '--net', net, '--diameter', str(PF.VIA_D), '--hole', str(PF.VIA_H)] + base, 600)
        if rc == 0:
            rec['written'].append({'via': [net, vx, vy]})
            log(' via OK %s (%s,%s)' % (net, vx, vy))
        else:
            rec['failed'].append({'via': [net, vx, vy], 'tail': (so or '')[-200:]})
            log(' via 失败 %s (%s,%s): %s' % (net, vx, vy, (so or '')[-140:].replace('\n', ' ')))
    if rec['failed']:
        rec['error'] = '有对象未完成：%d 项' % len(rec['failed'])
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
json.dump(rec, open('.work_route_20261205/bridge/B07A_POOL2_b1_fix1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('DONE', rec.get('after_counts'), 'passed=', rec.get('after_passed'), 'err=', rec.get('error'))
