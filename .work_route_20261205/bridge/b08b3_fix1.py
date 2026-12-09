#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B08b3 收尾（一次性，持edalock）：
删 +VLED L1撞车阶梯9段(a3efae05 cf872490 c914252b 83f46342 0d21f6d3 8b5c6c5f 74fccbf6 f35c13e3 e393bc8b)
与 abcad8dd 簇 L1 两段(d1e5a0cf 81ffa601)；
画替代桥：+VLED 1e25b393 的 L17 路径、abcad8dd 的 L16 路径、3109/1e3e 两孔替代桥（读 _bfs_paths.json）。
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

DEL_LINES = ['a3efae05', 'cf872490', 'c914252b', '83f46342', '0d21f6d3', '8b5c6c5f',
             '74fccbf6', 'f35c13e3', 'e393bc8b', 'd1e5a0cf', '81ffa601']
CLUSTERS = ['1e25b393', 'abcad8dd', '3109f2e6', '1e3e0c54']
FRONT = {'1e25b393': ('+VLED', 938.0, 295.7), 'abcad8dd': ('+VLED', 898.0, 335.7),
         '3109f2e6': ('+5V', 1592.9, 534.0), '1e3e0c54': ('+5V', 1947.0, 816.8)}

board = 'B08A_FC1_b3'
paths = json.load(open('.work_route_20261205/bridge/%s_bfs_paths.json' % board, encoding='utf-8'))
rec = {'board': board, 'deleted': [], 'written': [], 'failed': []}
with eda_lock(timeout=7200, tag='b08b3-bridge-fix'):
    proj, pcb = PF.resolve(board)
    win = PF.window()
    base = ['--doc', pcb, '--project', proj, '--window', win]
    rc, so = PF.call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                      '--skip-version-check', '--window', win], 900)
    log('project open rc=%d' % rc)
    n = PF.ready(base, pcb, proj, win)
    if not n:
        rec['error'] = '文档未就绪'
        json.dump(rec, open('.work_route_20261205/bridge/B08A_FC1_b3_fix1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print(json.dumps(rec, ensure_ascii=False)[:1000]); sys.exit(1)
    log('就绪（%d 个器件）' % n)
    snap0 = PF.snapshot(base)
    idmap = {}
    for l in snap0['copper']['lines']:
        idmap[str(l.get('primitiveId'))[:8]] = str(l.get('primitiveId'))
    d0 = PF.drc_run(base)
    c0 = ((d0.get('result') or {}).get('counts') if isinstance(d0.get('result'), dict) else None) or (d0.get('counts') if isinstance(d0, dict) else None) or {}
    rec['before_counts'] = c0
    log('写前 DRC counts=%s' % c0)
    for short in DEL_LINES:
        did = idmap.get(short)
        if not did:
            rec['failed'].append({'del': short, 'why': 'not found'})
            log('del %s NOT FOUND' % short)
            continue
        code = "await eda.pcb_PrimitiveLine.delete('%s'); return 'ok';" % did
        rc, so = PF.call(['debug', 'exec', '--window', win, '--code', code], 600)
        rec['deleted'].append({'id': short, 'rc': rc})
        log('del line %s rc=%d' % (short, rc))
        if rc != 0:
            rec['failed'].append({'del': short, 'rc': rc})
    # 新画替代桥（含前置折线）
    newlines = []; newvias = set(); vianet = {}
    for k in CLUSTERS:
        v = paths.get(k)
        if not v: continue
        net, tx, ty = FRONT[k]
        s0 = v['segs'][0]
        if abs(s0['x1'] - tx) > 0.5 and abs(s0['y1'] - ty) > 0.5:
            newlines.append((net, s0['layer'], tx, ty, s0['x1'], ty))
            newlines.append((net, s0['layer'], s0['x1'], ty, s0['x1'], s0['y1']))
        for s in v['segs']:
            newlines.append((s['net'], s['layer'], s['x1'], s['y1'], s['x2'], s['y2']))
        for (vx, vy) in v['vias']:
            newvias.add((vx, vy)); vianet[(vx, vy)] = net
    seen = set(); uniq = []
    for t in newlines:
        key = (t[0], t[1], round(t[2], 1), round(t[3], 1), round(t[4], 1), round(t[5], 1))
        rkey = (t[0], t[1], round(t[4], 1), round(t[5], 1), round(t[2], 1), round(t[3], 1))
        if key in seen or rkey in seen: continue
        seen.add(key); uniq.append(t)
    for (net, lay, x1, y1, x2, y2) in uniq:
        rc, so = PF.call(['pcb', 'track', '--x1', '%.2f' % x1, '--y1', '%.2f' % y1,
                          '--x2', '%.2f' % x2, '--y2', '%.2f' % y2,
                          '--layer', str(lay), '--net', net, '--width', '6'] + base, 600)
        if rc == 0:
            rec['written'].append({'net': net, 'layer': lay, 'x1': x1, 'y1': y1, 'x2': x2, 'y2': y2})
        else:
            rec['failed'].append({'line': [net, lay, x1, y1, x2, y2], 'tail': (so or '')[-160:]})
            log(' track 失败 %s L%s: %s' % (net, lay, (so or '')[-140:].replace('\n', ' ')))
    for (vx, vy) in sorted(newvias):
        net = vianet[(vx, vy)]
        rc, so = PF.call(['pcb', 'via', '--x', '%.2f' % vx, '--y', '%.2f' % vy,
                          '--net', net, '--diameter', str(PF.VIA_D), '--hole', str(PF.VIA_H)] + base, 600)
        if rc == 0:
            rec['written'].append({'via': [net, vx, vy]})
            log(' via OK %s (%s,%s)' % (net, vx, vy))
        else:
            rec['failed'].append({'via': [net, vx, vy], 'tail': (so or '')[-160:]})
            log(' via 失败 %s (%s,%s)' % (net, vx, vy))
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
json.dump(rec, open('.work_route_20261205/bridge/B08A_FC1_b3_fix1.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('DONE', rec.get('after_counts'), 'passed=', rec.get('after_passed'), 'err=', rec.get('error'))
