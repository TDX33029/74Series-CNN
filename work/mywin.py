#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Pick *my* EasyEDA connector window, never the user's BM1746N1 window.

The connector exposes every open JLCEDA window.  `windows[0]` may be the user's
own design (BM1746N1) which must never be touched, so the id has to be chosen
by project identity instead of by list order.

Rules:
  * never return a window whose context.projectName is in DENY
    (default BM1746N1, override with EDA_DENY_PROJECTS=a,b)
  * if project_uuid is given, prefer the window that already has it open
  * otherwise prefer a window whose projectName looks like one of the split
    groups (B05R_/B06R_/B08R_/B09R_/B10R_...), else the only non-denied one
  * if nothing matches, raise: the caller must open the project explicitly
"""
import json, os, subprocess, sys

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
DENY = {x.strip() for x in os.environ.get('EDA_DENY_PROJECTS', 'BM1746N1').split(',') if x.strip()}
MINE = ('B04R_', 'B05R_', 'B06R_', 'B07R_', 'B08R_', 'B09R_', 'B10R_', 'B11R_',
        'B12R_', 'B13R_')


def windows():
    r = subprocess.run(['easyeda', 'health'], capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=ENV, timeout=120)
    s = (r.stdout or '') + (r.stderr or '')
    i = s.find('{')
    if i < 0:
        raise RuntimeError('no health json: ' + s[:200])
    d = json.JSONDecoder().raw_decode(s[i:])[0]
    return (d.get('found') or {}).get('raw', {}).get('windows') or []


def _alive(wid):
    """这个 windowId 现在还能用吗？

    2026-12-05 实测：daemon 重连后 `easyeda health` 里**同时**留着退役的注册项
    （273b1258）和新的（39192a13），两者 projectName 都是我们的工程，
    下面「同一工程就取第一个」的分支于是把退役 id 交出去，接下来每一条
    `--window 273b1258` 都回 `is not connected`，整块板白跑 5 分钟（B05A_b2）。
    """
    try:
        r = subprocess.run(['easyeda', 'project', 'info', '--window', wid],
                           capture_output=True, text=True, encoding='utf-8',
                           errors='replace', env=ENV, timeout=180)
        s = (r.stdout or '') + (r.stderr or '')
        bad = ('is not connected', 'STALE_WINDOW', 'no connector window',
               'not registered')
        return not any(b in s for b in bad)
    except Exception:
        return False


def my_window(project_uuid=None):
    # When two connector windows are registered, `project info` without --window
    # answers AMBIGUOUS_WINDOW and callers that ignore it loop for ~30 min.
    # EDA_WINDOW pins the id from `easyeda health`; it wins over every heuristic
    # below -- but only while it is still connected.  A pinned id goes stale the
    # moment the editor reconnects (K22), and a stale pin aborts a long write
    # mid-board (B07A-2 chunk 11), so it is validated first.
    pin = os.environ.get('EDA_WINDOW', '').strip()
    live = windows()
    if pin:
        if any(w.get('windowId') == pin for w in live) and _alive(pin):
            return pin
        print('mywin: pinned EDA_WINDOW %s is gone, falling back to discovery' % pin,
              file=sys.stderr)
    ws = [w for w in live
          if (w.get('context') or {}).get('projectName') not in DENY]
    if project_uuid:
        cand = [w for w in ws if (w.get('context') or {}).get('projectUuid') == project_uuid]
        for w in cand:
            if _alive(w['windowId']):
                return w['windowId']
    mine = [w for w in ws
            if ((w.get('context') or {}).get('projectName') or '').startswith(MINE)]
    for w in mine:
        if _alive(w['windowId']):
            return w['windowId']
    if len(ws) == 1 and _alive(ws[0]['windowId']):
        return ws[0]['windowId']
    # Two registrations of one editor window are common (the connector keeps the
    # old id until reconnect).  If every candidate is on the same project there
    # is nothing to disambiguate -- and refusing here blocked every writer while
    # the editor sat on the base project 74CNN-BRD-1129.  Pick the first **live**
    # one, never a DENY window (already filtered out above).
    if len({(w.get('context') or {}).get('projectUuid') for w in ws}) == 1:
        for w in ws:
            if _alive(w['windowId']):
                return w['windowId']
    raise RuntimeError(f'cannot identify my window among {len(ws)} candidates; '
                       f'projects={[ (w.get("context") or {}).get("projectName") for w in ws ]}')


if __name__ == '__main__':
    print(my_window(sys.argv[1] if len(sys.argv) > 1 else None))
