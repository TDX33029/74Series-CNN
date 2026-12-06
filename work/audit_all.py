#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B05~B10 全量现场审计（只读，不写 EDA）。

每块板读：走线段数、铺铜个数、DRC 的 Clearance/Connection 错误、未连信号网清单。
再结合离线 dump 算：信号网总数 → **布线成功率**。

输出 .work_route_20261205/audit_all.json（每板一行，可断点续跑）。

usage: audit_all.py [--only B08A_FC1] [--force]
"""
import argparse, json, os, re, subprocess, sys, time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
OUT = os.path.join(ROOT, '.work_route_20261205/audit_all.json')
POWER = {'GND', '+5V', '+VLED', ''}

PROJECTS = [
    ('B05A_POOL1', '2a6c04d9a5634c1a9af943051daac1b3'),
    ('B06A_CONV2', 'e454e80a3103434389e53635d4a89db0'),
    ('B07A_POOL2', '78a055e2e4a14292a593ca57aec5a066'),
    ('B08A_FC1',   '197637d5cdfa4d5cbfd230d61ead03b7'),
    ('B09A_FC2',   'dd45b3642e5d47e3ac763f4cfff3b711'),
    ('B10A_ARGMAX','5e8116b7091c4a7cbbeb685238d0ff3b'),
]

def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)

def call(args, timeout=300):
    env = dict(os.environ, MSYS_NO_PATHCONV='1')
    try:
        r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                           env=env, timeout=timeout)
    except subprocess.TimeoutExpired:
        return None
    s = (r.stdout or '').strip()
    i = s.find('{')
    if i < 0: return None
    try: return json.JSONDecoder().raw_decode(s[i:])[0]
    except Exception: return None

def win_id():
    for _ in range(3):
        d = call(['health'], 120) or {}
        ws = (((d.get('found') or {}).get('raw') or {}).get('windows') or [])
        if ws: return ws[0].get('windowId')
        time.sleep(5)
    return None

def jl(p):
    s = open(p, encoding='utf-8').read().strip()
    i = 0 if s[:1] in '{[' else min(k for k in (s.find('{'), s.find('[')) if k >= 0)
    return json.JSONDecoder().raw_decode(s[i:])[0]

def dump_nets(board):
    """返回 (信号网数, 全部网数)。board 形如 B08A_FC1_b3"""
    p = os.path.join(DUMPS, board + '.json')
    if not os.path.exists(p): return None, None
    d = jl(p)
    nets = set()
    for c in d.get('components') or []:
        for q in c.get('pads') or []:
            n = q.get('net')
            if n: nets.add(n)
    sig = {n for n in nets if n not in POWER}
    return len(sig), len(nets)

def board_key(eda_name):
    """B08A-3_FC1_PCB -> B08A_FC1_b3"""
    m = re.match(r'(B\d\dA)-(\d+)_([A-Z0-9]+)_PCB', eda_name or '')
    if not m: return None
    return '%s_%s_b%s' % (m.group(1), m.group(3), m.group(2))

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--only', default='')
    ap.add_argument('--force', action='store_true')
    a = ap.parse_args()
    W = win_id()
    if not W:
        log('!! 拿不到 windowId'); return 2
    log('windowId=%s' % W)
    rows = {}
    if os.path.exists(OUT):
        try: rows = {r['eda']: r for r in json.load(open(OUT, encoding='utf-8'))}
        except Exception: rows = {}
    for gname, guid in PROJECTS:
        if a.only and a.only != gname: continue
        log('=== %s ===' % gname)
        if call(['project', 'open', '--project-uuid', guid, '--allow-discard-unsaved',
                 '--skip-version-check', '--window', W], 600) is None:
            log('  !! project open 失败')
        time.sleep(1)
        r = subprocess.run(['easyeda', 'doc', 'ls', '--project', gname, '--window', W],
                           capture_output=True, text=True,
                           env=dict(os.environ, MSYS_NO_PATHCONV='1'), timeout=300)
        docs = []
        for ln in (r.stdout or '').splitlines():
            t = ln.replace('\u2605', ' ').strip()
            m = re.match(r'pcb\s+(\S+)\s+([0-9a-fA-F]{8,})', t)
            if m: docs.append((m.group(1), m.group(2)))
        log('  PCB 文档 %d 个' % len(docs))
        for name, uid in docs:
            if (not a.force) and name in rows and rows[name].get('ok'):
                log('  %-24s 已有结果，跳过' % name); continue
            rec = dict(eda=name, uuid=uid, group=gname, ok=False)
            tl = call(['pcb', 'track-list', '--doc', uid, '--window', W], 600)
            if isinstance(tl, dict):
                rec['tracks'] = (tl.get('result') or {}).get('count')
            pl = call(['pcb', 'pour-list', '--doc', uid, '--window', W], 300)
            if isinstance(pl, dict):
                rec['pours'] = (pl.get('result') or {}).get('count')
            dr = call(['pcb', 'drc', '--doc', uid, '--window', W], 900)
            if isinstance(dr, dict):
                v = (dr.get('result') or {}).get('violations') or []
                for cat in v:
                    nm = cat.get('name')
                    if nm == 'Clearance Error':
                        rec['clear'] = cat.get('count')
                    elif nm == 'Connection Error':
                        rec['conn'] = cat.get('count')
                        nets = []
                        for item in (cat.get('list') or []):
                            # 明细里每条带 net 字段或子 list
                            if isinstance(item, dict):
                                if item.get('net'): nets.append(item['net'])
                                for sub in (item.get('list') or []):
                                    if isinstance(sub, dict) and sub.get('net'): nets.append(sub['net'])
                        rec['conn_nets'] = sorted(set(nets))
                rec['clear'] = rec.get('clear', 0)
                rec['conn'] = rec.get('conn', 0)
                rec['drc_ok'] = True
                rec['ok'] = all(rec.get(k) is not None for k in ('tracks', 'pours'))
            bk = board_key(name)
            rec['board'] = bk
            s_, t_ = dump_nets(bk) if bk else (None, None)
            rec['sig_nets'] = s_
            rec['all_nets'] = t_
            if s_ and rec.get('conn_nets') is not None:
                un = {n for n in rec['conn_nets'] if n not in POWER}
                rec['unconn_sig'] = len(un)
                rec['rate'] = round(100.0 * (s_ - len(un)) / s_, 1)
                rec['unconn_list'] = sorted(un)
            rows[name] = rec
            log('  %-24s tracks=%-5s pours=%-3s clear=%-3s conn=%-4s 信号网=%-4s 未连=%-3s 成功率=%s%%'
                % (name, rec.get('tracks'), rec.get('pours'), rec.get('clear'),
                   rec.get('conn'), rec.get('sig_nets'), rec.get('unconn_sig'), rec.get('rate')))
            json.dump(sorted(rows.values(), key=lambda x: (x['group'], x['eda'])),
                      open(OUT, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log('DONE 共 %d 块' % len(rows))
    return 0

if __name__ == '__main__':
    raise SystemExit(main())
