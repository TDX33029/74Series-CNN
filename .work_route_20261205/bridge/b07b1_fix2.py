#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B07b1 第二轮修复（一次性，持edalock）：
fix1 后原生剩 Clearance 8 + Connection 7 + Netlist 1。
诊断（逐段离线已核 []）：
 - L16 互撞：+5V 链 (690,100)->(690,150)->(590,150) 与 +VLED 链 (690,120)->(690,150)->(570,150) 同走 L16。
   处置：删 +VLED 两线 ba991f1f(690,150->570,150) 与 592484fc(690,120->690,150)，改 L18 (690,120)->(690,170)->(570,170)，入 L18 ent47。
 - +VLED stub 线躺填充判未连（d9f0a0a5/752e0b3b + 孔cfc23563）：删 stub 线，改带孔接法：
   938-head: 孔(938,115.2)直下功能层 + L18 (938,115.2)->(920,120)->(900,120) + 孔(900,120)入铜（待原生复验）；
   918-head: 仅删 stub 线 a1eb1915(920,320->880,320) 与 48094458，保留孔 cfc23563(918,315.7) 与 bb234c21 段，靠孔压在 ent49 内立判（待复验）。
 - +VLED 尾段 28ba01ec(800,530->800,580) 压 +5V 线未连：删该段，改 L15 尾巴至 (800,740) + 孔(800,740) 入 ent48。
 - (860,380)->(730,380) a7e6370f 压 +5V 2669c73c 互撞且未连：整链删除（a7e6370f、9cb24c35、28ba01ec及尾链 e6fee6d8/f5ff60e8/2d0e1c51/6b98351c/7c3e14ff），
   改由 live L2 路径 (910,320)->(860,320)->(860,380) 重新接入：在 (860,380) 处画 L15 (860,380)->(860,530)->(800,530) 接尾巴起点（待复验）。
 - GND stub 316724b9 与 Q7032.2：L15 (3363,2230.22)->(3360,2230.22)->(3360,2210) + 孔(3360,2210) + L1 stub 至 (3350,2200) ent1。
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
DEL_LINES = ['ba991f1f', '592484fc', 'a7e6370f', '9cb24c35', '28ba01ec',
             'e6fee6d8', 'f5ff60e8', '2d0e1c51', '6b98351c', '7c3e14ff',
             'd9f0a0a5', '8e2b8278', 'a2bd4981', '752e0b3b', '48094458', 'a1eb1915']
LINES = [
    # L16 detour -> L18
    ('+VLED', 18, 690.0, 120.0, 690.0, 170.0),
    ('+VLED', 18, 690.0, 170.0, 570.0, 170.0),
    # 938-head带孔接法（删stub a2bd4981/752e0b3b后保留 c4bcc24a，新增折线）
    ('+VLED', 18, 920.0, 115.2, 920.0, 120.0),
    ('+VLED', 18, 920.0, 120.0, 900.0, 120.0),
    # 尾链接入：(860,380) -> L15 -> (800,530)
    ('+VLED', 15, 860.0, 380.0, 860.0, 530.0),
    ('+VLED', 15, 860.0, 530.0, 800.0, 530.0),
    # 尾巴 L15 (800,530)->...->(800,740)
    ('+VLED', 15, 800.0, 530.0, 800.0, 580.0),
    ('+VLED', 15, 800.0, 580.0, 790.0, 580.0),
    ('+VLED', 15, 790.0, 580.0, 790.0, 590.0),
    ('+VLED', 15, 790.0, 590.0, 780.0, 590.0),
    ('+VLED', 15, 780.0, 590.0, 780.0, 600.0),
    ('+VLED', 15, 780.0, 600.0, 770.0, 600.0),
    ('+VLED', 15, 770.0, 600.0, 770.0, 710.0),
    ('+VLED', 15, 770.0, 710.0, 780.0, 710.0),
    ('+VLED', 15, 780.0, 710.0, 780.0, 720.0),
    ('+VLED', 15, 780.0, 720.0, 790.0, 720.0),
    ('+VLED', 15, 790.0, 720.0, 790.0, 730.0),
    ('+VLED', 15, 790.0, 730.0, 800.0, 730.0),
    ('+VLED', 15, 800.0, 730.0, 800.0, 740.0),
    # GND bridge
    ('GND', 15, 3363.0, 2230.22, 3360.0, 2230.22),
    ('GND', 15, 3360.0, 2230.22, 3360.0, 2210.0),
    ('GND', 1, 3360.0, 2210.0, 3350.0, 2210.0),
    ('GND', 1, 3350.0, 2210.0, 3350.0, 2200.0),
]
VIAS = [
    ('+VLED', 938.0, 115.2), ('+VLED', 900.0, 120.0), ('+VLED', 800.0, 740.0),
    ('GND', 3360.0, 2210.0),
]

rec = {'board': board, 'deleted_lines': [], 'written': [], 'failed': []}
with eda_lock(timeout=7200, tag='b07b1-bridge-fix2'):
    proj, pcb = PF.resolve(board)
    win = PF.window()
    base = ['--doc', pcb, '--project', proj, '--window', win]
    rc, so = PF.call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                      '--skip-version-check', '--window', win], 900)
    log('project open rc=%d' % rc)
    n = PF.ready(base, pcb, proj, win)
    if not n:
        rec['error'] = '文档未就绪'
        json.dump(rec, open('.work_route_20261205/bridge/B07A_POOL2_b1_fix2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(json.dumps(rec, ensure_ascii=False)[:1000]); sys.exit(1)
    log('就绪（%d 个器件）' % n)
    snap0 = PF.snapshot(base)
    idmap = {}
    for l in snap0['copper']['lines']:
        idmap[str(l.get('primitiveId'))[:8]] = str(l.get('primitiveId'))
    missing = [s for s in DEL_LINES if s not in idmap]
    if missing:
        rec['error'] = '目标线不在现场，删除中止：%s' % missing
        log(rec['error'])
        json.dump(rec, open('.work_route_20261205/bridge/B07A_POOL2_b1_fix2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('ABORT', rec['error']); sys.exit(1)
    d0 = PF.drc_run(base)
    c0 = ((d0.get('result') or {}).get('counts') if isinstance(d0.get('result'), dict) else None) or (d0.get('counts') if isinstance(d0, dict) else None) or {}
    rec['before_counts'] = c0
    log('写前 DRC counts=%s' % c0)
    for short in DEL_LINES:
        did = idmap[short]
        code = "await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';" % did
        rc, so = PF.call(['debug', 'exec', '--window', win, '--code', code], 600)
        rec['deleted_lines'].append({'id': did, 'rc': rc})
        log('del line %s rc=%d' % (short, rc))
        if rc != 0: rec['failed'].append({'del_line': short, 'rc': rc})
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
json.dump(rec, open('.work_route_20261205/bridge/B07A_POOL2_b1_fix2.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('DONE', rec.get('after_counts'), 'passed=', rec.get('after_passed'), 'err=', rec.get('error'))
