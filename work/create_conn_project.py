#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""新建工程 74CNN-BRD-CONN 并加一块准备板 BACKPLANE（2026-12-13，只走 typed CLI）。

纪律：先 project find 防同名重复创建（unknown 只登记不盲目重试）；
create 必带 --open（G7）；board new 后用 getAllBoardsInfo 回读验证板存在。
全程持 edalock + 心跳，所有子调用硬超时。产物 .work_route_20261205/conn_project_prep_20261213.json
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

NAME = '74CNN-BRD-CONN'
BOARD = 'BACKPLANE'
OUT = '.work_route_20261205/conn_project_prep_20261213.json'
_stop = threading.Event()


def _hb():
    while not _stop.wait(45):
        try:
            heartbeat()
        except Exception:
            pass


def find_key(obj, needle):
    """递归找 key 含 needle（小写）的第一个字符串值。"""
    if isinstance(obj, dict):
        for k, v in obj.items():
            if needle in str(k).lower() and isinstance(v, str) and v:
                return v
        for v in obj.values():
            r = find_key(v, needle)
            if r:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = find_key(v, needle)
            if r:
                return r
    return None


def project_find(w, team):
    args = ['project', 'find', '--window', w, '--name', NAME, '--timeout', '120s']
    if team:
        args += ['--team', team]
    rc, so = P.cli(args, 300)
    d = P.jl(so) or {}
    return rc, d, so


def _strip_ctx(obj):
    if isinstance(obj, dict):
        return {k: _strip_ctx(v) for k, v in obj.items()
                if k not in ('mutationContext', 'context', 'mutationContextError')}
    if isinstance(obj, list):
        return [_strip_ctx(v) for v in obj]
    return obj


def interpret_find(d):
    # 实测结构: result={enumeration:{complete}, friendlyName, matches:[{friendlyName,teamUuid,uuid}], presence, teamUuid}
    # uuid 只能取 matches[].uuid 且 friendlyName 精确匹配；禁止全树找带 uuid 的键（会命中 teamUuid/context）。
    r = (d or {}).get('result') if isinstance(d, dict) else None
    if not isinstance(r, dict):
        return 'unknown', None
    for m in r.get('matches') or []:
        if isinstance(m, dict) and m.get('friendlyName') == NAME and m.get('uuid'):
            return 'found', m['uuid']
    enum = r.get('enumeration') or {}
    if r.get('presence') == 'absent' and enum.get('complete') is True:
        return 'absent', None
    if r.get('presence') == 'found':
        return 'unknown', None
    return r.get('presence') or 'unknown', None


def cli_project_uuid(w):
    """CLI project info 的 context（无活动文档时 getCurrentProjectInfo 可能为空）。"""
    try:
        rc, so = P.cli(['project', 'info', '--window', w], 180)
        d = _strip_ctx(P.jl(so) or {})
    except Exception:
        return None, None
    ctx = d.get('context') or {}
    if ctx.get('projectUuid'):
        return ctx.get('projectUuid'), ctx.get('projectName')
    res = d.get('result') or {}
    if isinstance(res, dict) and res.get('uuid'):
        return res.get('uuid'), res.get('friendlyName') or res.get('name')
    return None, None


def main():
    t = threading.Thread(target=_hb, daemon=True)
    t.start()
    rec = {'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'name': NAME, 'board': BOARD, 'steps': []}
    try:
        w = P.find_window()
        if not w:
            P.log('!! 无窗口')
            rec['error'] = 'no window'
            return 2
        rec['window'] = w
        P.log('window %s' % w)
        full = P.exec_val(w, 'var p=await eda.dmt_Project.getCurrentProjectInfo();'
                             'return JSON.stringify(p||null);')
        team = find_key(full, 'team') if isinstance(full, dict) else None
        rec['team_from_current'] = team
        rec['current_keys'] = sorted(full.keys()) if isinstance(full, dict) else None
        P.log('当前工程 keys=%s team=%s' % (rec['current_keys'], (team or '')[:8]))
        rc, d, so = project_find(w, team)
        state, fuuid = interpret_find(d)
        rec['find1'] = {'rc': rc, 'state': state, 'uuid': fuuid, 'tail': so[-500:]}
        P.log('find#1 rc=%d state=%s uuid=%s' % (rc, state, (fuuid or '')[:8]))
        uuid = fuuid if state == 'found' else None
        if state == 'unknown' and team:
            rc, d, so = project_find(w, None)
            state2, fuuid2 = interpret_find(d)
            rec['find_no_team'] = {'rc': rc, 'state': state2, 'uuid': fuuid2, 'tail': so[-500:]}
            P.log('find(no team) rc=%d state=%s uuid=%s' % (rc, state2, (fuuid2 or '')[:8]))
            if state2 == 'found':
                uuid, state = fuuid2, 'found'
        if not uuid:
            P.log('创建工程 %s …' % NAME)
            # 注意：team_from_current 是个人空间归属 UUID，不能当 --team 传
            # （实测 EDA_CALL_FAILED: Project creation returned no UUID，
            #  与 skill references/project-import.md 的对照结论一致）-> 省略 --team
            args = ['project', 'create', '--name', NAME, '--open', '--window', w]
            rc, so = P.cli(args, 600)
            d = P.jl(so) or {}
            cuuid = find_key(d, 'projectuuid') or find_key(d, 'uuid')
            rec['create'] = {'rc': rc, 'uuid': cuuid, 'tail': so[-800:]}
            P.log('create rc=%d uuid=%s' % (rc, (cuuid or '')[:8]))
            uuid = cuuid
            if not uuid or rc != 0:
                # 回查防盲目重发（响应丢了但工程可能已建）
                rc2, d2, so2 = project_find(w, team)
                state2, fuuid2 = interpret_find(d2)
                rec['find_after_create'] = {'state': state2, 'uuid': fuuid2}
                P.log('create 后回查 state=%s uuid=%s' % (state2, (fuuid2 or '')[:8]))
                if state2 == 'found':
                    uuid = fuuid2
        if not uuid:
            rec['error'] = 'project uuid unknown'
            P.log('!! 工程 uuid 未知，停（不盲目重试）')
            json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            return 3
        rec['project_uuid'] = uuid
        cli_uuid, cli_name = cli_project_uuid(w)
        rec['cli_info_before_open'] = {'uuid': cli_uuid, 'name': cli_name}
        if cli_uuid != uuid and not P.open_project(w, uuid):
            cli_uuid, cli_name = cli_project_uuid(w)
            rec['cli_info_after_open'] = {'uuid': cli_uuid, 'name': cli_name}
            if cli_uuid != uuid:
                rec['error'] = 'open failed'
                P.log('!! 切到新工程失败 (cli uuid=%s)' % (cli_uuid or '')[:8])
                json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
                return 3
        cur = P.current_project(w)
        if cur.get('u') != uuid:
            cur = {'u': cli_uuid, 'n': cli_name}
        rec['verified_project'] = cur
        P.log('前台工程确认 %s (%s)' % (cur.get('n'), (cur.get('u') or '')[:8]))
        boards = P.boards_info(w)
        rec['boards_before'] = boards
        P.log('新工程现有板 %d: %s' % (len(boards), [b.get('name') for b in boards]))
        names = [b.get('name') for b in boards]
        if BOARD not in names and 'Board2' in names:
            # board new 已建 Board2 但宿主拒绝创建时改名（警告原文见上轮回执）-> 事后 typed rename
            P.log('Board2 已在，尝试 rename -> %s …' % BOARD)
            rc, so = P.cli(['board', 'rename', '--name', 'Board2', '--new', BOARD,
                            '--project', uuid, '--window', w], 300)
            rec['board_rename'] = {'rc': rc, 'tail': so[-800:]}
            P.log('board rename rc=%d' % rc)
        elif BOARD not in names:
            P.log('建准备板 %s …' % BOARD)
            rc, so = P.cli(['board', 'new', '--project', uuid, '--name', BOARD, '--window', w], 600)
            rec['board_new'] = {'rc': rc, 'tail': so[-800:]}
            P.log('board new rc=%d' % rc)
        boards = P.boards_info(w)
        rec['boards_after'] = boards
        names = [b.get('name') for b in boards]
        hit = [b for b in boards if b.get('name') == BOARD]
        P.log('回读板 %d %s，%s 在位=%s' % (len(boards), names, BOARD, bool(hit)))
        json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        if hit:
            return 0
        if 'Board2' in names:
            rec['partial'] = 'prep board exists as Board2 (rename refused)'
            json.dump(rec, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
            return 5
        return 4
    finally:
        _stop.set()


if __name__ == '__main__':
    with eda_lock(timeout=1800, tag='create-conn-project'):
        raise SystemExit(main())
