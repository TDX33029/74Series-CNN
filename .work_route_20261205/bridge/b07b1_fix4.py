#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B07b1 第四轮修复（一次性，持edalock）：
fix3 后剩 Clearance 2 + Connection 4 + Netlist 1。处置：
 - 删双孔新孔 049624ce(800,740)（与既有 151abf20 同坐标判 Hole-to-Hole），保留既有孔；
   删整条 L15 尾巴 14 段（含 a25ec7bd），尾巴脱钩（其连通性待原生判定，既有孔处在 ent48）。
 - 删 L16 交叉线 fae8cd19 (900,120)->(690,120)，改画 L18 (900,120)->(690,120)（已核 []），
   与既有 L18 detour (690,120)->(690,170)->(570,170) 同层对接。
 - 删 938 头新孔 409089f1(900,120)（原生判未连，L16 链 9294ac3e/f5192267/3bab4476 已接既有孔 89485fc7），
   删 L18 折线 35405747/d112bc13。
 - 918 头：孔 cfc23563 仍未连。既有 L2 微段链 bb234c21 之外，在 L18 补 (920,320)->(860,320) 与既有 stub 57d1892d 对接（已核 []），
   使 (918,315.7) 孔与链头形成同层端点对接（待复验）。
 - 860 stub 57d1892d 本轮不动（fix3 后它仍报未连，与 ent48 的关系待与 918 新对接一起复验）。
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
DEL_LINES = ['a25ec7bd', '6f741c15', '70895cf7', '78e54d83', '7f3d87b4', '28d13559',
             '6e468d17', '06078c32', 'adb1b622', '87295951', '81f17323', 'eed3ed09',
             'd21606bb', '5b3a1d04', 'fae8cd19', '35405747', 'd112bc13']
DEL_VIAS = ['049624ce', '409089f1']
LINES = [
    ('+VLED', 18, 900.0, 120.0, 690.0, 120.0),
    ('+VLED', 18, 920.0, 320.0, 860.0, 320.0),
]

rec = {'board': board, 'deleted_lines': [], 'deleted_vias': [], 'written': [], 'failed': []}
with eda_lock(timeout=7200, tag='b07b1-bridge-fix4'):
    proj, pcb = PF.resolve(board)
    win = PF.window()
    base = ['--doc', pcb, '--project', proj, '--window', win]
    rc, so = PF.call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                      '--skip-version-check', '--window', win], 900)
    log('project open rc=%d' % rc)
    n = PF.ready(base, pcb, proj, win)
    if not n:
        rec['error'] = '文档未就绪'
        json.dump(rec, open('.work_route_20261205/bridge/B07A_POOL2_b1_fix4.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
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
        json.dump(rec, open('.work_route_20261205/bridge/B07A_POOL2_b1_fix4.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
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
            log(' track OK %s L%s (%s,%s)->(%s,%s)' % (net, lay, x1, y1, x2, y2))
        else:
            rec['failed'].append({'line': [net, lay, x1, y1, x2, y2], 'tail': (so or '')[-200:]})
            log(' track 失败: %s' % (so or '')[-160:].replace('\n', ' '))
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
json.dump(rec, open('.work_route_20261205/bridge/B07A_POOL2_b1_fix4.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('DONE', rec.get('after_counts'), 'passed=', rec.get('after_passed'), 'err=', rec.get('error'))
