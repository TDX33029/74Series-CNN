#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""底板 PCB 连接器排序放置（2026-12-13）：从左往右倒序，中心距 8mm，竖放 90°，y 居中。

依据侦察：板框 x[0,11811.02] y[-3543.31,0] mil；连接器竖放 bbox 205x3226.5 mil。
边距 8mm 口径总宽 13204mil(335mm) 超出板宽 11811mil 放不下，故间隔按中心距 8mm
(314.9606mil)：总占 8079mil(205mm)，右侧余 ~3550mil 不处理。最左 bbox 左边距 100mil。
步骤：逐件 patch rotation=90（已90跳过）-> --center 定中心 -> pcb save ->
关页重开复读断言（顺序/节距/y居中/不出板框/旋转）。偏差超差者第二轮纠偏再验。
"""
import json
import os
import sys
import threading
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import probe_boards_20261213 as P  # noqa: E402
from edalock import eda_lock, heartbeat  # noqa: E402

OUT = '.work_route_20261205/place_connectors_20261213.json'
NEW_PROJ = '5218875c427a46369f7d4bcb0aa34f82'
PCB = 'd37f0e53933ec064'
OUTLINE = {'minX': 0.0, 'maxX': 11811.0236, 'minY': -3543.3071, 'maxY': 0.0}
PITCH = 314.9606          # 8mm 中心距 (mil)
BOX_W = 205.0             # 竖放 bbox 宽 (mil, 实测)
BOX_H = 3226.5            # 竖放 bbox 高 (mil, 实测)
LEFT_MARGIN = 100.0       # 最左连接器 bbox 左边距 (mil)
CY = (OUTLINE['minY'] + OUTLINE['maxY']) / 2.0
CX0 = OUTLINE['minX'] + LEFT_MARGIN + BOX_W / 2.0

# 从左往右（倒序）：与原理图页序相反
ORDER = [
    ('B12-3_HOSTIO', 'J21103'), ('B12-2_HOSTIO', 'J21102'), ('B12-1_HOSTIO', 'J21101'),
    ('B11-2_BUSFAB', 'J21002'), ('B11-1_BUSFAB', 'J21001'),
] + [('B04R_CONV1-%d' % i, 'J204%02d' % i) for i in range(11, 0, -1)] + \
    [('B03-%d_MEMORY' % i, 'J2020%d' % i) for i in range(8, 0, -1)] + [
    ('B02_TIMING', 'J20101'), ('B01_SUPERVISOR', 'J20001'),
]
_stop = threading.Event()

REOPEN_JS = r'''
try { await eda.dmt_EditorControl.closeDocument("__TAB__"); } catch(e) {}
await new Promise(function(r){setTimeout(r,1500);});
const t = await eda.dmt_EditorControl.openDocument("__PCB__");
await new Promise(function(r){setTimeout(r,1500);});
return String(t);
'''


def _hb():
    while not _stop.wait(45):
        try:
            heartbeat()
        except Exception:
            pass


def list_comps(w):
    rc, so = P.cli(['pcb', 'list', '--window', w, '--include-bbox'], 600)
    d = P.jl(so) or {}
    res = d.get('result')
    comps = res if isinstance(res, list) else ((res or {}).get('components') or [])
    return comps, rc, so


def pid_of(c):
    for k in ('primitiveId', 'id', 'Id'):
        if c.get(k):
            return c[k]
    return None


def center_of(c):
    cen = c.get('center') or {}
    if isinstance(cen, dict) and cen.get('x') is not None:
        return cen['x'], cen['y']
    b = c.get('bbox') or {}
    return (b['minX'] + b['maxX']) / 2.0, (b['minY'] + b['maxY']) / 2.0


def reopen_pcb(w):
    code = REOPEN_JS.replace('__TAB__', PCB + '@' + NEW_PROJ).replace('__PCB__', PCB)
    return P.exec_val(w, code, timeout=300)


def verify(w, rec, tag):
    comps, rc, so = list_comps(w)
    by_des = {}
    for c in comps:
        if isinstance(c, dict) and c.get('designator'):
            by_des[c['designator']] = c
    rows, bad = [], []
    for i, (board, des) in enumerate(ORDER):
        c = by_des.get(des)
        exp_x = CX0 + i * PITCH
        if not c:
            bad.append([board, 'missing'])
            continue
        cx, cy = center_of(c)
        b = c.get('bbox') or {}
        row = {'board': board, 'des': des, 'idx': i, 'cx': cx, 'cy': cy,
               'exp_x': exp_x, 'dx': cx - exp_x, 'dy': cy - CY,
               'rotation': c.get('rotation'), 'bbox': b}
        rows.append(row)
        if (abs(row['dx']) > 1.0 or abs(row['dy']) > 1.0 or c.get('rotation') not in (90, 90.0)
                or b.get('minX', -1e9) < OUTLINE['minX'] - 0.01
                or b.get('maxX', 1e9) > OUTLINE['maxX'] + 0.01
                or b.get('minY', -1e9) < OUTLINE['minY'] - 0.01
                or b.get('maxY', 1e9) > OUTLINE['maxY'] + 0.01):
            bad.append([board, 'dx=%.2f dy=%.2f rot=%s bbox=%s' % (row['dx'], row['dy'], c.get('rotation'), b)])
    # 相邻中心距
    pitches = []
    srows = sorted(rows, key=lambda r: r['cx'])
    for a, b in zip(srows, srows[1:]):
        pitches.append(round(b['cx'] - a['cx'], 3))
    rec[tag] = {'rows': rows, 'bad': bad, 'pitches': pitches,
                'order_by_x': [r['des'] for r in srows]}
    P.log('%s: bad=%d pitches_unique=%s' % (tag, len(bad), sorted(set(pitches))))
    return bad


def main():
    t = threading.Thread(target=_hb, daemon=True)
    t.start()
    rec = {'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'pitch_mil': PITCH,
           'cx0': CX0, 'cy': CY, 'order': ORDER, 'passes': {}}
    try:
        w = P.find_window()
        if not w:
            return 2
        if not P.open_project(w, NEW_PROJ):
            return 3
        r = P.open_first_sch_page(w, PCB)
        P.log('PCB open %s' % r)
        comps, rc, so = list_comps(w)
        rec['initial_count'] = len(comps)
        rec['initial_keys'] = sorted(comps[0].keys()) if comps else []
        by_des = {}
        for c in comps:
            if isinstance(c, dict) and c.get('designator'):
                by_des[c['designator']] = c
        rec['missing_initial'] = [des for _, des in ORDER if des not in by_des]
        P.log('初始器件 %d keys=%s 缺失=%s' % (len(comps), rec['initial_keys'], rec['missing_initial']))
        if rec['missing_initial']:
            json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            return 4
        for pas in (1, 2):
            prec = {}
            rec['passes'][str(pas)] = prec
            for i, (board, des) in enumerate(ORDER):
                c = by_des.get(des)
                pid = pid_of(c) if c else None
                ent = {'pid': pid}
                prec[des] = ent
                if not pid:
                    ent['error'] = 'no primitiveId'
                    continue
                if c.get('rotation') not in (90, 90.0):
                    rc, so = P.cli(['pcb', 'modify', '--window', w, '--id', pid,
                                    '--patch', '{"rotation":90}'], 300)
                    ent['rotate_rc'] = rc
                    ent['rotate_tail'] = so[-500:]
                    if rc != 0:
                        P.log('!! %s rotate rc=%d tail=%s' % (des, rc, so[-300:]))
                        json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
                        return 5
                exp_x = CX0 + i * PITCH
                rc, so = P.cli(['pcb', 'modify', '--window', w, '--id', pid, '--center',
                                '--x', '%.4f' % exp_x, '--y', '%.4f' % CY], 300)
                ent['center_rc'] = rc
                ent['exp_x'] = exp_x
                if rc != 0:
                    ent['center_tail'] = so[-500:]
                    P.log('!! %s center rc=%d tail=%s' % (des, rc, so[-300:]))
                P.log('pass%d %2d %-18s %s cx=%.1f rc_rot=%s rc_ctr=%d'
                      % (pas, i, board, des, exp_x, ent.get('rotate_rc'), rc))
            rc, so = P.cli(['pcb', 'save', '--window', w], 300)
            prec['save'] = {'rc': rc, 'saved_true': '"saved": true' in so, 'tail': so[-400:]}
            P.log('pass%d save rc=%d saved_true=%s' % (pas, rc, prec['save']['saved_true']))
            json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            rv = reopen_pcb(w)
            P.log('reopen PCB -> %s' % rv)
            bad = verify(w, rec, 'verify%d' % pas)
            json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            if not bad:
                P.log('PASS pass%d' % pas)
                return 0
            P.log('pass%d 仍有偏差 %d，下一轮纠偏' % (pas, len(bad)))
            comps, rc, so = list_comps(w)
            by_des = {c['designator']: c for c in comps
                      if isinstance(c, dict) and c.get('designator')}
        return 6
    finally:
        _stop.set()


if __name__ == '__main__':
    with eda_lock(timeout=3600, tag='place-connectors'):
        raise SystemExit(main())
