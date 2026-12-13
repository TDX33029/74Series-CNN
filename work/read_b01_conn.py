#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只读：打开 B01_Conn 页为活动页，typed sch list/geometry 读 J20001 身份与几何。"""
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

OUT = '.work_route_20261205/b01_conn_list.json'
_stop = threading.Event()


def _hb():
    while not _stop.wait(45):
        try:
            heartbeat()
        except Exception:
            pass


def find_j20001(obj):
    if isinstance(obj, dict):
        if obj.get('designator') == 'J20001':
            return obj
        for v in obj.values():
            r = find_j20001(v)
            if r:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = find_j20001(v)
            if r:
                return r
    return None


def main():
    t = threading.Thread(target=_hb, daemon=True)
    t.start()
    rec = {'at': time.strftime('%Y-%m-%d %H:%M:%S')}
    try:
        probe = json.load(open('.work_route_20261205/probe_boards_20261213.json', encoding='utf-8'))
        b01 = None
        for p in (probe.get('projects') or {}).values():
            for b in p.get('boards') or []:
                if b.get('board') == 'B01_SUPERVISOR':
                    b01 = b
        conn = [x for x in b01['pages'] if x.get('n') == 'B01_Conn'][0]
        rec['conn_page'] = conn
        w = P.find_window()
        if not w:
            return 2
        rec['window'] = w
        P.log('open 74CNN-BRD …')
        if not P.open_project(w, '86c1d8c59be2462ebb49fab075a5c297'):
            P.log('!! open failed')
            return 3
        r = P.open_first_sch_page(w, conn['u'])
        rec['open_conn_page'] = r
        P.log('B01_Conn open -> %s' % r)
        if not (isinstance(r, dict) and r.get('t') == 1):
            return 4
        rc, so = P.cli(['sch', 'list', '--window', w, '--include-device-identity',
                        '--include-pins', '--include-wires'], 600)
        rec['list_rc'] = rc
        rec['list_tail'] = so[-1500:]
        d = P.jl(so) or {}
        rec['list_full'] = d
        j = find_j20001(d)
        rec['j20001'] = j
        if j:
            P.log('J20001 keys=%s' % sorted(j.keys()))
            P.log('device=%s' % (j.get('device') or 'n/a'))
            scal = {k: j.get(k) for k in ('x', 'y', 'rotation', 'mirror', 'subPartName')
                    if k in j}
            P.log('scalars=%s' % scal)
            pins = j.get('pins') or []
            P.log('pins=%d first=%s last=%s' % (len(pins), pins[:1], pins[-1:] if pins else []))
        else:
            P.log('!! J20001 not found; result keys=%s'
                  % (sorted((d.get('result') or {}).keys()) if isinstance(d, dict) else type(d)))
        rc2, so2 = P.cli(['sch', 'geometry', '--window', w], 600)
        rec['geometry_rc'] = rc2
        rec['geometry_tail'] = so2[-800:]
        rec['geometry'] = P.jl(so2)
        P.log('geometry rc=%d' % rc2)
        json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        P.log('DONE -> %s' % OUT)
        return 0 if j else 4
    finally:
        _stop.set()


if __name__ == '__main__':
    with eda_lock(timeout=1800, tag='read-b01-conn-v2'):
        raise SystemExit(main())
