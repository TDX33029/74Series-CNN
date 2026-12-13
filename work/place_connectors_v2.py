#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""底板连接器二次放置（2026-12-13，用户补充规格）：
中心距 12mm（首中心在板框左边线 x=0、尾中心在右边线 x=11811.02，两端 bbox 各溢出
102.5mil，板框由用户后调）；底边对齐且距板框底边 100mil；全部保持 90°
（脚1供电端朝下，已用焊盘坐标核实；B03-1 的 +VLED 在1/2脚但供电块仍在脚1端，不翻转）。
顺序：从左往右倒序 B12-3 ... B01。存盘后关页重开断言：次序/节距/底边齐平/脚1在下。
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

OUT = '.work_route_20261205/place_connectors_v2_20261213.json'
NEW_PROJ = '5218875c427a46369f7d4bcb0aa34f82'
PCB = 'd37f0e53933ec064'
OUTLINE = {'minX': 0.0, 'maxX': 11811.0236, 'minY': -3543.3071, 'maxY': 0.0}
PITCH = (OUTLINE['maxX'] - OUTLINE['minX']) / 25.0   # 472.440944 mil = 12mm
BOX_H = 3226.5
BOT_MARGIN = 100.0
TARGET_MINY = OUTLINE['minY'] + BOT_MARGIN
CY = TARGET_MINY + BOX_H / 2.0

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
    rc, so = P.cli(['pcb', 'list', '--window', w, '--include-bbox', '--include-pads'], 900)
    d = P.jl(so) or {}
    res = d.get('result')
    comps = res if isinstance(res, list) else ((res or {}).get('components') or [])
    return comps, rc


def center_of(c):
    cen = c.get('center') or {}
    if isinstance(cen, dict) and cen.get('x') is not None:
        return cen['x'], cen['y']
    b = c.get('bbox') or {}
    return (b['minX'] + b['maxX']) / 2.0, (b['minY'] + b['maxY']) / 2.0


def pad_y(c, num):
    for pd in c.get('pads') or []:
        if str(pd.get('padNumber')) == str(num):
            return pd.get('y')
    return None


def verify(w, rec, tag):
    comps, rc = list_comps(w)
    by_des = {c['designator']: c for c in comps if isinstance(c, dict) and c.get('designator')}
    rows, bad = [], []
    for i, (board, des) in enumerate(ORDER):
        c = by_des.get(des)
        exp_x = OUTLINE['minX'] + i * PITCH
        if not c:
            bad.append([board, 'missing'])
            continue
        cx, cy = center_of(c)
        b = c.get('bbox') or {}
        p1y, p64y = pad_y(c, 1), pad_y(c, 64)
        row = {'board': board, 'des': des, 'idx': i, 'cx': cx, 'cy': cy,
               'exp_x': exp_x, 'dx': cx - exp_x, 'minY': b.get('minY'), 'maxY': b.get('maxY'),
               'rotation': c.get('rotation'), 'pad1_y': p1y, 'pad64_y': p64y}
        rows.append(row)
        probs = []
        if abs(row['dx']) > 0.5:
            probs.append('dx=%.3f' % row['dx'])
        if abs((b.get('minY') or 0) - TARGET_MINY) > 0.5:
            probs.append('minY=%s target=%.4f' % (b.get('minY'), TARGET_MINY))
        if c.get('rotation') not in (90, 90.0):
            probs.append('rot=%s' % c.get('rotation'))
        if p1y is None or p64y is None or not (p1y < p64y):
            probs.append('power_end_not_down p1y=%s p64y=%s' % (p1y, p64y))
        if probs:
            bad.append([board, ';'.join(probs)])
    srows = sorted(rows, key=lambda r: r['cx'])
    pitches = [round(b['cx'] - a['cx'], 4) for a, b in zip(srows, srows[1:])]
    minys = [r['minY'] for r in rows]
    rec[tag] = {'rows': rows, 'bad': bad, 'pitches': pitches,
                'order_by_x': [r['des'] for r in srows],
                'minY_spread': (max(minys) - min(minys)) if minys else None}
    P.log('%s bad=%d pitch_unique=%s minY_spread=%s'
          % (tag, len(bad), sorted(set(pitches)), rec[tag]['minY_spread']))
    return bad


def main():
    t = threading.Thread(target=_hb, daemon=True)
    t.start()
    rec = {'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'pitch_mil': PITCH, 'cy': CY,
           'target_minY': TARGET_MINY, 'order': ORDER, 'passes': {}}
    try:
        w = P.find_window()
        if not w:
            return 2
        if not P.open_project(w, NEW_PROJ):
            return 3
        r = P.open_first_sch_page(w, PCB)
        P.log('PCB open %s' % r)
        comps, rc = list_comps(w)
        by_des = {c['designator']: c for c in comps if isinstance(c, dict) and c.get('designator')}
        rec['initial_count'] = len(comps)
        rec['missing_initial'] = [des for _, des in ORDER if des not in by_des]
        P.log('初始器件 %d 缺失=%s' % (len(comps), rec['missing_initial']))
        if rec['missing_initial']:
            json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            return 4
        for pas in (1, 2):
            prec = {}
            rec['passes'][str(pas)] = prec
            for i, (board, des) in enumerate(ORDER):
                c = by_des.get(des)
                pid = c.get('primitiveId') if c else None
                ent = {'pid': pid}
                prec[des] = ent
                if not pid:
                    ent['error'] = 'no primitiveId'
                    continue
                if c.get('rotation') not in (90, 90.0):
                    rc, so = P.cli(['pcb', 'modify', '--window', w, '--id', pid,
                                    '--patch', '{"rotation":90}'], 300)
                    ent['rotate_rc'] = rc
                    if rc != 0:
                        ent['rotate_tail'] = so[-500:]
                        P.log('!! %s rotate rc=%d' % (des, rc))
                        json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
                        return 5
                exp_x = OUTLINE['minX'] + i * PITCH
                rc, so = P.cli(['pcb', 'modify', '--window', w, '--id', pid, '--center',
                                '--x', '%.4f' % exp_x, '--y', '%.4f' % CY], 300)
                ent['center_rc'] = rc
                ent['exp_x'] = exp_x
                if rc != 0:
                    ent['center_tail'] = so[-500:]
                P.log('pass%d %2d %-18s %s cx=%.1f ctr_rc=%d' % (pas, i, board, des, exp_x, rc))
            rc, so = P.cli(['pcb', 'save', '--window', w], 300)
            prec['save'] = {'rc': rc, 'saved_true': '"saved": true' in so}
            P.log('pass%d save rc=%d saved=%s' % (pas, rc, prec['save']['saved_true']))
            json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            rv = P.exec_val(w, REOPEN_JS.replace('__TAB__', PCB + '@' + NEW_PROJ)
                            .replace('__PCB__', PCB), timeout=300)
            P.log('reopen -> %s' % rv)
            bad = verify(w, rec, 'verify%d' % pas)
            json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            if not bad:
                P.log('PASS pass%d' % pas)
                return 0
            P.log('pass%d bad=%d 纠偏下一轮' % (pas, len(bad)))
            comps, rc = list_comps(w)
            by_des = {c['designator']: c for c in comps
                      if isinstance(c, dict) and c.get('designator')}
        return 6
    finally:
        _stop.set()


if __name__ == '__main__':
    with eda_lock(timeout=3600, tag='place-connectors-v2'):
        raise SystemExit(main())
