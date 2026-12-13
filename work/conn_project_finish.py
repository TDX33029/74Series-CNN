#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""收尾：打开已创建的 74CNN-BRD-CONN，把 board new 建出的 Board2 改名为 BACKPLANE。

背景（2026-12-13 实测）：window 无活动文档/无当前工程时 getCurrentProjectInfo 与
project info 都不可用，project create 会 "returned no UUID"。但 project find 带 team
仍可用（inspect_find 实测 matches[0].uuid=5218875c…）。teamUuid 取自首轮创建时
getCurrentProjectInfo 全量回读（conn_project_prep 首跑回执 team_from_current），
脚本内先尝试现场推导，取不到才用该已记录值，并全程回读核验。
产物：.work_route_20261205/conn_project_finish_20261213.json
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
import create_conn_project as C  # noqa: E402
from edalock import eda_lock, heartbeat  # noqa: E402

OUT = '.work_route_20261205/conn_project_finish_20261213.json'
FALLBACK_TEAM = '7999a2753da64eee830ed4ed09f87366'  # 首轮 getCurrentProjectInfo 回读记录
_stop = threading.Event()


def _hb():
    while not _stop.wait(45):
        try:
            heartbeat()
        except Exception:
            pass


def main():
    t = threading.Thread(target=_hb, daemon=True)
    t.start()
    rec = {'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'steps': {}}
    try:
        w = P.find_window()
        if not w:
            rec['error'] = 'no window'
            P.log('!! 无窗口')
            return 2
        rec['window'] = w
        P.log('window %s' % w)
        full = P.exec_val(w, 'var p=await eda.dmt_Project.getCurrentProjectInfo();'
                             'return JSON.stringify(p||null);')
        team = C.find_key(full, 'team') if isinstance(full, dict) else None
        rec['team_live'] = team
        if not team:
            team = FALLBACK_TEAM
            rec['team_source'] = 'recorded from first create run'
            P.log('现场 team 不可用，使用已记录 team %s…' % team[:8])
        rc, d, so = C.project_find(w, team)
        state, uuid = C.interpret_find(d)
        rec['find'] = {'rc': rc, 'state': state, 'uuid': uuid, 'tail': so[-400:]}
        P.log('find rc=%d state=%s uuid=%s' % (rc, state, (uuid or '')[:8]))
        if state != 'found' or not uuid:
            rec['error'] = 'project not found via find'
            json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            return 3
        rec['project_uuid'] = uuid
        cli_uuid, cli_name = C.cli_project_uuid(w)
        if cli_uuid != uuid:
            ok = P.open_project(w, uuid)
            rec['open_project_api'] = ok
            P.log('open_project -> %s' % ok)
            if not ok:
                cli_uuid, cli_name = C.cli_project_uuid(w)
                rec['cli_after'] = {'uuid': cli_uuid, 'name': cli_name}
                if cli_uuid != uuid:
                    rec['error'] = 'open failed'
                    json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
                    return 3
        cur = P.current_project(w)
        rec['verified_project'] = cur if cur.get('u') == uuid else {'u': cli_uuid, 'n': cli_name}
        P.log('前台确认 %s' % rec['verified_project'])
        boards = P.boards_info(w)
        rec['boards_before'] = boards
        names = [b.get('name') for b in boards]
        P.log('现有板 %s' % names)
        if C.BOARD not in names and 'Board2' in names:
            rc, so = P.cli(['board', 'rename', '--name', 'Board2', '--new', C.BOARD,
                            '--project', uuid, '--window', w], 300)
            rec['rename'] = {'rc': rc, 'tail': so[-800:]}
            P.log('board rename Board2->%s rc=%d' % (C.BOARD, rc))
        boards = P.boards_info(w)
        rec['boards_after'] = boards
        names = [b.get('name') for b in boards]
        hit = C.BOARD in names
        rec['prep_board_present'] = hit
        P.log('回读板 %s，%s 在位=%s' % (names, C.BOARD, hit))
        json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        return 0 if hit else 5
    finally:
        _stop.set()


if __name__ == '__main__':
    with eda_lock(timeout=1800, tag='conn-project-finish'):
        raise SystemExit(main())
