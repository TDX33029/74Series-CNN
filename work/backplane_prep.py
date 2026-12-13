#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""底板 Phase A（2026-12-13）：新板框侦察 -> 六层设置+保存重载核验 -> 连接器重排 -> dump。

规格：倒序从左往右（B12-3 最左 ... B01 最右），中心距 12mm，首 bbox 左边距 100mil，
底边对齐且距板框下边 100mil，全部 90°（脚1供电端朝下，保持不变）。板框由用户已改 320x100mm，
本脚本现读其真实坐标。dump 原样落盘 backplane_dump_raw.json 供离线平移/修正/规划。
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

OUT = '.work_route_20261205/backplane_prep_20261213.json'
DUMP_OUT = '.work_route_20261205/backplane_dump_raw.json'
NEW_PROJ = '5218875c427a46369f7d4bcb0aa34f82'
PCB = 'd37f0e53933ec064'
PITCH = 472.44094488188976  # 12mm in mil
LEFT_MARGIN = 100.0
BOT_MARGIN = 100.0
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


def find_key(obj, needle):
    if isinstance(obj, dict):
        for k, v in obj.items():
            if needle == str(k).lower():
                return v
        for v in obj.values():
            r = find_key(v, needle)
            if r is not None:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = find_key(v, needle)
            if r is not None:
                return r
    return None


def save_rec(rec):
    json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


def list_comps(w, pads=False):
    args = ['pcb', 'list', '--window', w, '--include-bbox']
    if pads:
        args.append('--include-pads')
    rc, so = P.cli(args, 900)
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


ORDER = [
    ('B12-3_HOSTIO', 'J21103'), ('B12-2_HOSTIO', 'J21102'), ('B12-1_HOSTIO', 'J21101'),
    ('B11-2_BUSFAB', 'J21002'), ('B11-1_BUSFAB', 'J21001'),
] + [('B04R_CONV1-%d' % i, 'J204%02d' % i) for i in range(11, 0, -1)] + \
    [('B03-%d_MEMORY' % i, 'J2020%d' % i) for i in range(8, 0, -1)] + [
    ('B02_TIMING', 'J20101'), ('B01_SUPERVISOR', 'J20001'),
]


def main():
    t = threading.Thread(target=_hb, daemon=True)
    t.start()
    rec = {'at': time.strftime('%Y-%m-%d %H:%M:%S')}
    try:
        w = P.find_window()
        if not w:
            return 2
        if not P.open_project(w, NEW_PROJ):
            return 3
        r = P.open_first_sch_page(w, PCB)
        P.log('PCB open %s' % r)
        # 板框 + 层数现状
        rc, so = P.cli(['pcb', 'dump', '--window', w, '--no-silk', '--no-rules'], 900)
        dump = P.jl(so) or {}
        outline = find_key(dump, 'outline') or {}
        pts = outline.get('points') or []
        xs = [p[0] for p in pts]
        ys = [p[1] for p in pts]
        rect = {'minX': min(xs), 'maxX': max(xs), 'minY': min(ys), 'maxY': max(ys)}
        rec['outline_points'] = pts
        rec['rect'] = rect
        rec['size_mm'] = {'w': (rect['maxX'] - rect['minX']) / 39.3701,
                          'h': (rect['maxY'] - rect['minY']) / 39.3701}
        rec['dump_copper_layers'] = find_key(dump, 'copperlayers')
        P.log('板框 rect=%s size_mm=%s copper=%s' % (rect, rec['size_mm'], rec['dump_copper_layers']))
        rc, so = P.cli(['pcb', 'layers', '--window', w], 300)
        rec['layers_before'] = (P.jl(so) or {}).get('result')
        P.log('layers before: %s' % json.dumps(rec['layers_before'], ensure_ascii=False)[:400])
        save_rec(rec)
        # 六层设置（全 SIGNAL 默认）
        rc, so = P.cli(['pcb', 'stackup', 'set', '--window', w, '--layers', '6'], 600)
        rec['stackup_set'] = {'rc': rc, 'tail': so[-600:]}
        P.log('stackup set 6 rc=%d' % rc)
        rc, so = P.cli(['pcb', 'save', '--window', w], 300)
        rec['save1'] = {'rc': rc, 'saved_true': '"saved": true' in so}
        P.log('save1 %s' % rec['save1'])
        v = P.exec_val(w, REOPEN_JS.replace('__TAB__', PCB + '@' + NEW_PROJ).replace('__PCB__', PCB),
                       timeout=300)
        P.log('reopen -> %s' % v)
        rc, so = P.cli(['pcb', 'layers', '--window', w], 300)
        rec['layers_after'] = (P.jl(so) or {}).get('result')
        cnt = find_key(rec['layers_after'], 'copperlayercount')
        if cnt is None and isinstance(rec['layers_after'], list):
            cnt = len(rec['layers_after'])
        rec['copper_count_after'] = cnt
        P.log('layers after copper=%s' % cnt)
        save_rec(rec)
        if cnt != 6:
            rec['error'] = 'stackup did not persist to 6 layers'
            save_rec(rec)
            return 4
        # 放置（新板框）
        comps, rc = list_comps(w, pads=True)
        by_des = {c['designator']: c for c in comps if isinstance(c, dict) and c.get('designator')}
        rec['missing'] = [des for _, des in ORDER if des not in by_des]
        if rec['missing']:
            save_rec(rec)
            return 4
        sample = by_des[ORDER[0][1]]
        bb = sample.get('bbox') or {}
        box_w = bb['maxX'] - bb['minX']
        box_h = bb['maxY'] - bb['minY']
        rec['box'] = {'w': box_w, 'h': box_h}
        cx0 = rect['minX'] + LEFT_MARGIN + box_w / 2.0
        cy = rect['minY'] + BOT_MARGIN + box_h / 2.0
        rec['placement'] = {'pitch': PITCH, 'cx0': cx0, 'cy': cy,
                            'last_cx': cx0 + 25 * PITCH,
                            'last_right': cx0 + 25 * PITCH + box_w / 2.0,
                            'rect_maxX': rect['maxX']}
        P.log('placement box=%sx%s cx0=%.1f cy=%.1f last_right=%.1f rect_maxX=%.1f'
              % (box_w, box_h, cx0, cy, rec['placement']['last_right'], rect['maxX']))
        prec = {}
        rec['place_pass'] = prec
        for i, (board, des) in enumerate(ORDER):
            c = by_des[des]
            pid = c.get('primitiveId')
            ent = {'pid': pid}
            prec[des] = ent
            if c.get('rotation') not in (90, 90.0):
                rc, so = P.cli(['pcb', 'modify', '--window', w, '--id', pid,
                                '--patch', '{"rotation":90}'], 300)
                ent['rotate_rc'] = rc
                if rc != 0:
                    ent['rotate_tail'] = so[-400:]
                    P.log('!! %s rotate rc=%d' % (des, rc))
                    save_rec(rec)
                    return 5
            exp_x = cx0 + i * PITCH
            rc, so = P.cli(['pcb', 'modify', '--window', w, '--id', pid, '--center',
                            '--x', '%.4f' % exp_x, '--y', '%.4f' % cy], 300)
            ent['center_rc'] = rc
            ent['exp_x'] = exp_x
            if rc != 0:
                ent['center_tail'] = so[-400:]
                P.log('!! %s center rc=%d' % (des, rc))
            P.log('place %2d %-18s %s cx=%.1f rc=%d' % (i, board, des, exp_x, rc))
        rc, so = P.cli(['pcb', 'save', '--window', w], 300)
        rec['save2'] = {'rc': rc, 'saved_true': '"saved": true' in so}
        P.log('save2 %s' % rec['save2'])
        save_rec(rec)
        v = P.exec_val(w, REOPEN_JS.replace('__TAB__', PCB + '@' + NEW_PROJ).replace('__PCB__', PCB),
                       timeout=300)
        P.log('reopen2 -> %s' % v)
        comps, rc = list_comps(w, pads=True)
        by_des = {c['designator']: c for c in comps if isinstance(c, dict) and c.get('designator')}
        rows, bad = [], []
        for i, (board, des) in enumerate(ORDER):
            c = by_des.get(des)
            if not c:
                bad.append([board, 'missing'])
                continue
            cx, cy2 = center_of(c)
            b = c.get('bbox') or {}
            exp_x = cx0 + i * PITCH
            p1y, p64y = pad_y(c, 1), pad_y(c, 64)
            row = {'board': board, 'des': des, 'idx': i, 'cx': cx, 'cy': cy2,
                   'exp_x': exp_x, 'dx': cx - exp_x, 'minY': b.get('minY'), 'maxY': b.get('maxY'),
                   'minX': b.get('minX'), 'maxX': b.get('maxX'), 'rotation': c.get('rotation'),
                   'pad1_y': p1y, 'pad64_y': p64y}
            rows.append(row)
            probs = []
            if abs(row['dx']) > 0.5:
                probs.append('dx=%.3f' % row['dx'])
            if abs((b.get('minY') or 0) - (rect['minY'] + BOT_MARGIN)) > 0.5:
                probs.append('minY=%s' % b.get('minY'))
            if c.get('rotation') not in (90, 90.0):
                probs.append('rot=%s' % c.get('rotation'))
            if p1y is None or p64y is None or not (p1y < p64y):
                probs.append('power_not_down')
            if (b.get('minX', 1e18) < rect['minX'] - 0.01 or b.get('maxX', -1e18) > rect['maxX'] + 0.01
                    or b.get('minY', 1e18) < rect['minY'] - 0.01 or b.get('maxY', -1e18) > rect['maxY'] + 0.01):
                probs.append('outside_outline')
            if probs:
                bad.append([board, ';'.join(probs)])
        srows = sorted(rows, key=lambda r: r['cx'])
        rec['verify'] = {'rows': rows, 'bad': bad,
                         'pitches': [round(b['cx'] - a['cx'], 4) for a, b in zip(srows, srows[1:])],
                         'order_by_x': [r['des'] for r in srows]}
        P.log('verify bad=%d' % len(bad))
        save_rec(rec)
        if bad:
            return 6
        # 最终 dump（规划输入原始件）
        rc, so = P.cli(['pcb', 'dump', '--window', w, '--no-silk', '--no-rules'], 900)
        dump2 = P.jl(so)
        json.dump(dump2, open(DUMP_OUT, 'w', encoding='utf-8'), ensure_ascii=False)
        rec['dump_saved'] = DUMP_OUT
        rec['dump_components'] = len((dump2 or {}).get('components') or [])
        P.log('dump saved comps=%s -> %s' % (rec['dump_components'], DUMP_OUT))
        save_rec(rec)
        return 0
    finally:
        _stop.set()


if __name__ == '__main__':
    with eda_lock(timeout=3600, tag='backplane-prep-v3'):
        raise SystemExit(main())
