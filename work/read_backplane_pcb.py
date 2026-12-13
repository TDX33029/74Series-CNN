#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只读：Board2 PCB 的板框与连接器包围盒现状。产物 backplane_pcb_dump.json / backplane_pcb_list.json"""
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

NEW_PROJ = '5218875c427a46369f7d4bcb0aa34f82'
_stop = threading.Event()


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


def main():
    t = threading.Thread(target=_hb, daemon=True)
    t.start()
    rec = {'at': time.strftime('%Y-%m-%d %H:%M:%S')}
    try:
        w = P.find_window()
        if not w:
            return 2
        if not P.open_project(w, NEW_PROJ):
            P.log('!! open project failed')
            return 3
        boards = P.boards_info(w)
        b2 = [b for b in boards if b.get('name') == 'Board2'][0]
        rec['board2'] = b2
        rec['boards'] = boards
        P.log('Board2 %s' % b2)
        r = P.open_first_sch_page(w, b2['pcb'])
        rec['open_pcb'] = r
        P.log('open PCB -> %s' % r)
        rc, so = P.cli(['pcb', 'list', '--window', w, '--include-bbox'], 600)
        rec['list_rc'] = rc
        lst = P.jl(so)
        rec['list_full'] = lst
        rc2, so2 = P.cli(['pcb', 'dump', '--window', w, '--no-silk', '--no-rules'], 900)
        rec['dump_rc'] = rc2
        dump = P.jl(so2)
        rec['dump_full'] = dump
        outline = find_key(dump, 'outline')
        rec['outline'] = outline
        P.log('outline=%s' % json.dumps(outline, ensure_ascii=False)[:800])
        # 组件摘要
        res = (lst or {}).get('result') if isinstance(lst, dict) else None
        comps = []
        if isinstance(res, list):
            comps = res
        elif isinstance(res, dict):
            comps = res.get('components') or []
        elif isinstance(lst, list):
            comps = lst
        rec['comp_count'] = len(comps)
        summ = []
        for c in comps:
            if isinstance(c, dict):
                summ.append({'des': c.get('designator'), 'x': c.get('x'), 'y': c.get('y'),
                             'rotation': c.get('rotation'), 'layer': c.get('layer'),
                             'bbox': c.get('bbox'), 'center': c.get('center')})
        summ.sort(key=lambda z: (z.get('des') or ''))
        rec['comp_summary'] = summ
        for s in summ[:5]:
            P.log(' %s' % s)
        if len(summ) > 5:
            P.log(' ... +%d more' % (len(summ) - 5))
        sizes = {(round((s['bbox'] or {}).get('maxX', 0) - (s['bbox'] or {}).get('minX', 0), 1),
                  round((s['bbox'] or {}).get('maxY', 0) - (s['bbox'] or {}).get('minY', 0), 1))
                 for s in summ if isinstance(s.get('bbox'), dict)}
        rec['bbox_sizes'] = sorted(sizes)
        P.log('bbox sizes (w,h mil): %s' % sorted(sizes))
        json.dump(rec, open('.work_route_20261205/backplane_pcb_recon_20261213.json', 'w',
                            encoding='utf-8'), ensure_ascii=False, indent=1)
        P.log('DONE')
        return 0
    finally:
        _stop.set()


if __name__ == '__main__':
    with eda_lock(timeout=1800, tag='read-backplane-pcb'):
        raise SystemExit(main())
