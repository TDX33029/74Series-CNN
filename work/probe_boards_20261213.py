#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""只读盘点（2026-12-13）：74CNN-BRD 的 B01/B02/B03/B11/B12 与 74CNN-BRD-1129 的 B04。

通道：官方桥 49620 未监听时按 K182 用第三方连接器 debug exec 调同一套 eda.* API。
只做：切工程 -> getAllBoardsInfo / getAllPcbsInfo 列板 -> 逐板 openDocument 首张原理图页
验证 documentType==1。不导网表、不跑 DRC、不写不保存。全程持 edalock + 心跳，全部子调用有硬超时。
产物：.work_route_20261205/probe_boards_20261213.json
"""
import json
import os
import re
import subprocess
import sys
import threading
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
from edalock import eda_lock, heartbeat  # noqa: E402

OUT = '.work_route_20261205/probe_boards_20261213.json'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
PROJECTS = [
    ('86c1d8c59be2462ebb49fab075a5c297', '74CNN-BRD', ('B01', 'B02', 'B03', 'B11', 'B12')),
    ('f915e75a7ef6476a9362d994bfcd2727', '74CNN-BRD-1129', ('B04',)),
]
_stop = threading.Event()


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def _hb():
    while not _stop.wait(45):
        try:
            heartbeat()
        except Exception:
            pass


def jl(t):
    if not t:
        return None
    i = min([k for k in (t.find('{'), t.find('[')) if k >= 0] or [-1])
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(t[i:])[0]
    except Exception:
        return None


def cli(args, timeout=300):
    r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


def find_window():
    rc, so = cli(['health'], 90)
    d = jl(so) or {}
    # K166：v1.24.0 窗口走顶层 windows；旧字段 found.raw.windows 恒空
    ws = d.get('windows') or ((d.get('found') or {}).get('raw') or {}).get('windows') or []
    return ws[0].get('windowId') if ws else None


def exec_val(w, code, timeout=300):
    """debug exec 并取 result.value；字符串形式的 JSON 自动解析。"""
    rc, so = cli(['debug', 'exec', '--window', w, '--timeout', '120', '--code', code], timeout)
    d = jl(so) or {}
    v = (d.get('result') or {}).get('value')
    if isinstance(v, str) and v[:1] in '[{':
        try:
            return json.loads(v)
        except Exception:
            return v
    return v


def current_project(w):
    v = exec_val(w, 'var p=await eda.dmt_Project.getCurrentProjectInfo();'
                    'return JSON.stringify(p?{u:p.uuid,n:p.name}:null);')
    return v if isinstance(v, dict) else {}


def open_project(w, uuid):
    cur = current_project(w)
    if cur.get('u') == uuid:
        return True
    log('  切工程 -> %s…' % uuid[:8])
    try:
        rc, so = cli(['project', 'open', '--project-uuid', uuid, '--allow-discard-unsaved',
                      '--skip-version-check', '--window', w], 300)
        d = jl(so) or {}
        res = d.get('result') or {}
        log('  CLI project open rc=%d verified=%s uuid=%s'
            % (rc, res.get('verified'), (res.get('uuid') or '')[:8]))
    except Exception as e:
        log('  CLI project open 异常: %s' % e)
    for _ in range(6):
        cur = current_project(w)
        if cur.get('u') == uuid:
            return True
        time.sleep(3)
    # 兜底：官方 API 直接切（K182：CLI 清单接口坏时此路仍可用）
    try:
        v = exec_val(w, 'return String(await eda.dmt_Project.openProject("%s"));' % uuid)
        log('  API openProject -> %s' % v)
    except Exception as e:
        log('  API openProject 异常: %s' % e)
    for _ in range(6):
        cur = current_project(w)
        if cur.get('u') == uuid:
            return True
        time.sleep(3)
    return False


def boards_info(w):
    code = ('var b=await eda.dmt_Board.getAllBoardsInfo();'
            'return JSON.stringify(b.map(function(x){return {'
            'name:x.name, sch:x.schematic&&x.schematic.uuid,'
            'pcb:x.pcb&&x.pcb.uuid,'
            'pages:(x.schematic&&x.schematic.page||[]).map(function(p){'
            'return {n:p.name,u:p.uuid};})} }));')
    for i in range(6):
        v = exec_val(w, code)
        if isinstance(v, list) and v:
            return v
        log('  getAllBoardsInfo 空（第%d次），等 5s…' % (i + 1))
        time.sleep(5)
    return v if isinstance(v, list) else []


def pcbs_info(w):
    code = ('const r = await eda.dmt_Pcb.getAllPcbsInfo();'
            'return JSON.stringify(r.map(function(x){return {n:x.parentBoardName,u:x.uuid};}));')
    for i in range(10):
        v = exec_val(w, code)
        if isinstance(v, list) and v:
            return {x['n']: x['u'] for x in v if x.get('n')}
        log('  getAllPcbsInfo 空（第%d次），等 5s…' % (i + 1))
        time.sleep(5)
    return {}


def open_first_sch_page(w, page_uuid):
    code = ('const t = await eda.dmt_EditorControl.openDocument("%s");'
            'await new Promise(function(r){setTimeout(r,1200);});'
            'const doc = await eda.dmt_SelectControl.getCurrentDocumentInfo();'
            'return JSON.stringify({tab:String(t), t:doc&&doc.documentType,'
            ' u:doc&&(doc.documentUuid||doc.uuid||null),'
            ' n:doc&&(doc.name||doc.documentName||null)});' % page_uuid)
    return exec_val(w, code)


def group_of(name, prefixes):
    m = re.match(r'(B\d\d)', name or '')
    return m.group(1) if m and m.group(1) in prefixes else None


def main():
    t = threading.Thread(target=_hb, daemon=True)
    t.start()
    res = {'at': time.strftime('%Y-%m-%d %H:%M:%S'), 'projects': {}}
    try:
        w = find_window()
        if not w:
            log('!! 无窗口（daemon windows 为空）')
            res['error'] = 'no window'
            return 2
        log('window %s' % w)
        res['window'] = w
        cur = current_project(w)
        log('起始前台工程: %s (%s)' % (cur.get('n'), (cur.get('u') or '')[:8]))
        res['initial_project'] = cur
        for uuid, expect_name, prefixes in PROJECTS:
            prec = {'uuid': uuid, 'expect_name': expect_name, 'groups': {}, 'boards': []}
            res['projects'][expect_name] = prec
            if not open_project(w, uuid):
                prec['error'] = 'project open failed'
                log('!! 工程打不开 %s' % expect_name)
                json.dump(res, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
                continue
            cur = current_project(w)
            prec['actual_name'] = cur.get('n')
            log('工程确认 %s (uuid %s)' % (cur.get('n'), (cur.get('u') or '')[:8]))
            boards = boards_info(w)
            pcbs = pcbs_info(w)
            prec['total_boards'] = len(boards)
            prec['total_pcbs'] = len(pcbs)
            prec['all_board_names'] = sorted(b['name'] for b in boards)
            log('  全工程板 %d，PCB 文档 %d' % (len(boards), len(pcbs)))
            matched = [b for b in boards if group_of(b.get('name'), prefixes)]
            matched.sort(key=lambda b: b['name'])
            log('  目标组命中 %d 块' % len(matched))
            for b in matched:
                rec = {'board': b['name'], 'group': group_of(b['name'], prefixes),
                       'sch_uuid': b.get('sch'), 'pcb_uuid': b.get('pcb'),
                       'pcb_doc_present': b['name'] in pcbs,
                       'pages': b.get('pages') or []}
                if rec['pages']:
                    try:
                        r = open_first_sch_page(w, rec['pages'][0]['u'])
                        rec['open_result'] = r
                        rec['sch_accessible'] = isinstance(r, dict) and r.get('t') == 1
                    except Exception as e:
                        rec['open_error'] = str(e)[:300]
                        rec['sch_accessible'] = False
                else:
                    rec['sch_accessible'] = False
                    rec['open_error'] = 'no schematic pages'
                prec['boards'].append(rec)
                prec['groups'][rec['group']] = prec['groups'].get(rec['group'], 0) + 1
                log('  %-22s pages=%d pcbDoc=%s schOpen=%s'
                    % (rec['board'], len(rec['pages']), rec['pcb_doc_present'],
                       rec['sch_accessible']))
                json.dump(res, open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        log('DONE -> %s' % OUT)
        return 0
    finally:
        _stop.set()


if __name__ == '__main__':
    with eda_lock(timeout=1800, tag='probe-boards-12-13'):
        raise SystemExit(main())
