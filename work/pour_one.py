#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""铺铜「一板一落实」（K116）：6 层 pour-fit → rebuild → save → reload → DRC。

用户 2026-12-06 定义：
  「完成全部布线之后开始处理难网…此时 EDA 没有占用，所以同步开始处理铺铜，
   处理完一张就落实一张，如果有多个完成了就依次完成落实，**不要抢占 EDA**。」

F1 层分配（AGENTS.md）：
  L1 GND / L2 +5V / L15 GND / L16 +5V / L17 GND / L18 +VLED

本脚本与 `pour_board.py` 的差别：
  * `pour_board.py` 用 CLI 的 `project open`，实测在网络/窗口抖动时 rc=1（switching 要时间）；
    这里改用**官方桥** `eda.dmt_Project.openProject()` 切工程（实测返回 "true" 才可信），
    切完再等 CLI 的 health 看到目标工程，才开始写。
  * 复用已有的 6 个铺铜定义（D 板可能已有一部分），**不重复创建**。
  * 验收判据（K81）：`drc` 非空 且 **`Clearance Error` 键不存在**（= 0 处），
    并且非电源未连网为 0。
  * 每块板**单独落实、单独验收**，一块失败不影响下一块。

usage:
  pour_one.py <board> [--dry]
  pour_one.py --list                 # 列出符合铺铜条件的板
"""
import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

ROOT = 'D:/Document/tempPrj/74Series-CNN'
OUT = os.path.join(ROOT, '.work_route_20261205/out')
POURDIR = os.path.join(ROOT, '.work_route_20261205/pour')
BRIDGE = 'http://localhost:49620'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
POWER = {'GND', '+5V', '+VLED'}
# F1：层 → 网
POURS = [(1, 'GND'), (2, '+5V'), (15, 'GND'), (16, '+5V'), (17, 'GND'), (18, '+VLED')]

sys.path.insert(0, os.path.join(ROOT, 'work'))
import groups as G                                     # noqa: E402


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def cli(args, out=None, timeout=1800):
    t0 = time.time()
    try:
        r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
        rc, txt = r.returncode, (r.stdout or '') + ('\n' + r.stderr if r.stderr else '')
    except subprocess.TimeoutExpired as e:
        rc, txt = 124, (e.stdout or '') + '\nTIMEOUT'
    if out:
        open(out, 'w', encoding='utf-8').write(txt)
    return rc, txt, time.time() - t0


def jl(txt):
    i = txt.find('{')
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(txt[i:])[0]
    except Exception:
        return None


def bridge(code, timeout=180):
    req = urllib.request.Request(
        BRIDGE + '/execute',
        data=json.dumps({'code': code}).encode('utf-8'),
        headers={'Content-Type': 'application/json'})
    with urllib.request.urlopen(req, timeout=timeout) as r:
        d = json.load(r)
    if not d.get('success'):
        raise RuntimeError(str(d.get('error'))[:200])
    return d.get('result')


def live_window_for(proj):
    """返回当前连着的、工程 == proj 的窗口 id（绝不返回别的工程）。"""
    rc, txt, _ = cli(['health'], timeout=120)
    d = jl(txt) or {}
    for w in (((d.get('found') or {}).get('raw') or {}).get('windows') or []):
        c = w.get('context') or {}
        if c.get('projectUuid') == proj:
            return w.get('windowId')
    return None


def ensure_project(proj, rounds=3):
    """用官方桥切工程，然后等 CLI health 看到它。"""
    if live_window_for(proj):
        return live_window_for(proj)
    log('  切工程 %s（官方桥）' % proj[:8])
    for k in range(rounds):
        try:
            r = bridge('try{return String(await eda.dmt_Project.openProject("%s"))}'
                       'catch(e){return "ERR "+String(e)}' % proj)
        except Exception as e:
            log('    桥调用失败: %s' % e)
            r = None
        log('    openProject -> %s' % r)
        for _ in range(12):
            time.sleep(5)
            w = live_window_for(proj)
            if w:
                return w
        log('    第 %d 轮仍看不到窗口，重试' % (k + 1))
    return None


def drc_counts(txt):
    d = jl(txt)
    if not d:
        return None, None
    c, nets = {}, {}
    def walk(n):
        if isinstance(n, dict):
            et = n.get('errorType')
            if isinstance(et, str):
                c[et] = c.get(et, 0) + 1
                if et == 'Connection Error':
                    k = n.get('net')
                    nets[k] = nets.get(k, 0) + 1
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(d.get('result'))
    return c, nets


def eligible():
    """failed=0 且已写 Clearance=0 的板。"""
    ok = []
    import glob
    for d in sorted(glob.glob(os.path.join(OUT, '*'))):
        b = os.path.basename(d)
        if '.bad' in b:
            continue
        pf = os.path.join(d, 'plan_final.json')
        ap = os.path.join(d, 'apply_apply_summary.json')
        if not (os.path.exists(pf) and os.path.exists(ap)):
            continue
        try:
            a = json.load(open(ap, encoding='utf-8'))
        except Exception:
            continue
        if not isinstance(a, dict):
            continue
        if (a.get('skip_reason') or '').startswith(('xlayer', 'layout')):
            continue
        drc = a.get('drc') if isinstance(a.get('drc'), dict) else {}
        if not (drc and drc.get('Clearance Error', 0) == 0
                and isinstance(a.get('tracks'), int)):
            continue
        try:
            p = json.load(open(pf, encoding='utf-8'))
        except Exception:
            continue
        if sum(1 for e in p if e.get('failed')) == 0:
            ok.append(b)
    return ok


def pour_one(board, dry=False):
    g, no = board.rsplit('_b', 1)
    proj = G.proj_of(g)
    doc = G.docs(g)[int(no)]['pcb']
    od = os.path.join(POURDIR, board)
    os.makedirs(od, exist_ok=True)
    if dry:
        log('%s -> %s (dry) proj=%s doc=%s' % (board, od, proj[:8], doc[:8]))
        return 0

    log('== %s  proj=%s pcb=%s' % (board, proj[:8], doc[:8]))
    w = ensure_project(proj)
    if not w:
        log('  !! 切不到工程 %s，放弃本板' % proj[:8])
        return 2
    common = ['--doc', doc, '--project', proj, '--window', w]

    # 1) 已有几个铺铜定义？只补缺的（避免重复创建）
    rc, txt, _ = cli(['pcb', 'pour-list'] + common, out=os.path.join(od, 'pours0.json'))
    have = {}
    d = jl(txt) or {}
    for p in ((d.get('result') or {}).get('pours') or []):
        have[int(p.get('layer') or 0)] = p.get('net')
    log('  已有铺铜 %d 个: %s' % (len(have), sorted(have.items())))

    made = 0
    for layer, net in POURS:
        if have.get(layer) == net:
            log('  L%d %-6s 已存在，跳过' % (layer, net))
            continue
        rc, txt, dt = cli(['pcb', 'pour-fit', '--net', net, '--layer', str(layer),
                           '--inset', '20'] + common,
                          out=os.path.join(od, 'fit_L%d.json' % layer), timeout=600)
        r = (jl(txt) or {}).get('result') or {}
        ok = bool(r.get('verified')) or bool(r.get('ok'))
        log('  L%d %-6s rc=%d verified=%s %.0fs' % (layer, net, rc, r.get('verified'), dt))
        if not ok:
            log('    ⚠ 本层未确认成功')
        made += 1

    # 2) rebuild → save → reload
    rc, txt, dt = cli(['pcb', 'pour-rebuild'] + common,
                      out=os.path.join(od, 'rebuild.json'), timeout=2400)
    log('  rebuild rc=%d %.0fs' % (rc, dt))
    rc, _, dt = cli(['pcb', 'save'] + common, out=os.path.join(od, 'save.txt'), timeout=300)
    log('  save rc=%d %.0fs' % (rc, dt))
    rc, _, dt = cli(['doc', 'reload'] + common, out=os.path.join(od, 'reload.txt'), timeout=600)
    log('  reload rc=%d %.0fs' % (rc, dt)) if rc else log('  reload ok %.0fs' % dt)

    # 3) 复核铺铜定义（必须 6 个、层/网都对）
    rc, txt, _ = cli(['pcb', 'pour-list'] + common, out=os.path.join(od, 'pours1.json'))
    d = jl(txt) or {}
    got = {int(p.get('layer') or 0): p.get('net')
           for p in ((d.get('result') or {}).get('pours') or [])}
    want = dict(POURS)
    match = (got == want)
    log('  铺铜复核 %d 个 %s' % (len(got), 'OK' if match else 'MISMATCH got=%s' % sorted(got.items())))

    # 4) DRC 验收（K81：drc 非空 + Clearance 键不存在 = 0 处）
    rc, txt, dt = cli(['pcb', 'drc'] + common, out=os.path.join(od, 'drc.json'), timeout=3000)
    c, nets = drc_counts(txt)
    if not c:
        log('  ❌ DRC 没跑成（无 JSON），本板不可信')
        return 3
    clear = c.get('Clearance Error', 0)
    sig = [k for k in (nets or {}) if k and k not in POWER]
    ok = (clear == 0 and not sig and match)
    log('  DRC %s  Clearance=%d  非电源未连=%d  %s'
        % (c, clear, len(sig), 'PASS' if ok else 'CHECK'))
    if sig:
        log('    非电源未连: %s' % sig[:8])

    rec = {'board': board, 'pcb': doc, 'project': proj,
           'pours': got, 'pours_match': match, 'made': made,
           'drc': c, 'clearance': clear, 'sig_nets': sig,
           'ok': ok, 'at': time.strftime('%Y-%m-%d %H:%M:%S')}
    json.dump(rec, open(os.path.join(od, 'pour_summary.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    return 0 if ok else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('board', nargs='?')
    ap.add_argument('--list', action='store_true')
    ap.add_argument('--dry', action='store_true')
    a = ap.parse_args()
    if a.list:
        e = eligible()
        log('符合铺铜条件（failed=0 且 Clearance=0）%d 块:' % len(e))
        for b in e:
            print('  ', b)
        return 0
    if not a.board:
        log('usage: pour_one.py <board> | --list')
        return 2
    return pour_one(a.board, a.dry)


if __name__ == '__main__':
    raise SystemExit(main())
