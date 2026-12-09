#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B08b3 第四轮收尾（一次性，持edalock）：
fix2 的 L15 两段 +5V 线画在 GND 层(L15)，接不到任何 +5V 铺铜（+5V 只有 L2/L16），是死铜；
自引孔 (880,280) 压 J3_10/J4_9 焊盘边距 5.1<6.0 且原生判未连，孔 (880,440) 压 FC_SHIFT_EN 线 0mil；
补线 stub a0c3a05e 原生判未连、实际不需要（其岛内 7092/9de6/b842/4545 均已通过原生连通判定，靠 45459743 孔压 J3.7/J4.8 焊盘接通）。
本轮只删这 5 个 fix2 自引对象（精确 ID，先从现场快照解析全称，找不到即中止），不画新线、不动连接器。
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

DEL_LINES = ['a0c3a05e', '158a8bde', '4a34b2e2']
DEL_VIAS = ['9db8f7f1', 'f2f96d49']

board = 'B08A_FC1_b3'
rec = {'board': board, 'deleted_lines': [], 'deleted_vias': [], 'failed': []}
with eda_lock(timeout=7200, tag='b08b3-bridge-fix3'):
    proj, pcb = PF.resolve(board)
    win = PF.window()
    base = ['--doc', pcb, '--project', proj, '--window', win]
    rc, so = PF.call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                      '--skip-version-check', '--window', win], 900)
    log('project open rc=%d' % rc)
    n = PF.ready(base, pcb, proj, win)
    if not n:
        rec['error'] = '文档未就绪'
        json.dump(rec, open('.work_route_20261205/bridge/B08A_FC1_b3_fix3.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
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
        rec['error'] = '目标对象不在现场快照中，中止删除：%s' % missing
        log(rec['error'])
        json.dump(rec, open('.work_route_20261205/bridge/B08A_FC1_b3_fix3.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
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
        log('del line %s (%s) rc=%d' % (short, did, rc))
        if rc != 0:
            rec['failed'].append({'del_line': short, 'rc': rc})
    for short in DEL_VIAS:
        did = idmap_v[short]
        code = "await eda.pcb_PrimitiveVia.delete('%s'); return 'ok';" % did
        rc, so = PF.call(['debug', 'exec', '--window', win, '--code', code], 600)
        rec['deleted_vias'].append({'id': did, 'rc': rc})
        log('del via %s (%s) rc=%d' % (short, did, rc))
        if rc != 0:
            rec['failed'].append({'del_via': short, 'rc': rc})
    if rec['failed']:
        rec['error'] = '有对象未删成，中止 pour/DRC，以免误判'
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
json.dump(rec, open('.work_route_20261205/bridge/B08A_FC1_b3_fix3.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('DONE', rec.get('after_counts'), 'passed=', rec.get('after_passed'), 'err=', rec.get('error'))
