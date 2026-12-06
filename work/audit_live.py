# -*- coding: utf-8 -*-
"""现场审计（只读）：逐板读 track 数 + 连接器 bbox 中心 + IC bbox 中心。
用途：事故后确认「有没有铜被清掉」「60p 连接器有没有被移动」「IC 有没有被移位」。
用法: audit_live.py --project B08R_FC1 [--docs uuid1,uuid2] [--out x.json]
"""
import argparse, json, os, re, subprocess, sys, time

def sh(args, timeout=300):
    env = dict(os.environ, MSYS_NO_PATHCONV='1')
    r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                       env=env, timeout=timeout)
    s = r.stdout.strip()
    i = s.find('{')
    if i < 0: return None
    try: return json.JSONDecoder().raw_decode(s[i:])[0]
    except Exception: return None

def win_id():
    d = sh(['health'], 120) or {}
    ws = (((d.get('found') or {}).get('raw') or {}).get('windows') or [])
    return ws[0].get('windowId') if ws else None

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--project', required=True)
    ap.add_argument('--docs', default='')
    ap.add_argument('--out', default='')
    a = ap.parse_args()
    W = win_id()
    if not W:
        print('!! 拿不到 windowId'); return 2
    print('windowId =', W)
    # 列文档
    # doc ls 返回的是表格文本，不是 JSON
    env = dict(os.environ, MSYS_NO_PATHCONV='1')
    r = subprocess.run(['easyeda', 'doc', 'ls', '--project', a.project,
                        '--window', W], capture_output=True, text=True,
                       env=env, timeout=180)
    docs = []
    for ln in (r.stdout or '').splitlines():
        t = ln.replace('★', ' ').strip()
        m = re.match(r'pcb\s+(\S+)\s+([0-9a-fA-F]{8,})', t)
        if m: docs.append((m.group(1), m.group(2)))
    if a.docs:
        want = set(x.strip() for x in a.docs.split(','))
        docs = [d for d in docs if d[1] in want]
    print('PCB 文档 %d 个' % len(docs))
    rows = []
    for name, uid in docs:
        tl = sh(['pcb', 'track-list', '--doc', uid, '--window', W], 300)
        cnt = None
        if isinstance(tl, dict):
            res = tl.get('result') or {}
            cnt = res.get('count')
        pl = sh(['pcb', 'list', '--doc', uid, '--include-bbox', '--window', W], 300)
        conns = {}
        ncomp = None
        if isinstance(pl, dict):
            res = pl.get('result') or {}
            comps = res.get('components') or []
            ncomp = len(comps)
            for c in comps:
                d = (c.get('designator') or '')
                if d in ('J1', 'J2', 'J3', 'J4'):
                    bb = c.get('bbox') or {}
                    conns[d] = (round((bb.get('minX', 0) + bb.get('maxX', 0)) / 2, 2),
                                round((bb.get('minY', 0) + bb.get('maxY', 0)) / 2, 2),
                                c.get('layer'))
        rows.append(dict(board=name, uuid=uid, tracks=cnt, comps=ncomp, conns=conns))
        print('%-26s tracks=%-6s comps=%-4s conns=%s' % (name, cnt, ncomp, conns), flush=True)
    if a.out:
        json.dump(rows, open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
        print('已写出', a.out)
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
