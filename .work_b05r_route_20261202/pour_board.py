#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Power pours for one board (F1): GND / +5V / +VLED on fixed layers.

usage: pour_board.py <pcb_uuid> <outdir> [--project <uuid>] [--skip-drc]

Layer plan (AGENTS.md F1, user 2026-12-02):
  L1 GND, L2 +5V, L15 GND, L16 +5V, L17 GND, L18 +VLED
Writes <outdir>/pour_drc.json and <outdir>/pour_summary.json.
"""
import json, os, subprocess, sys, time, collections

BASE = '.work_b05r_route_20261202'
ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
POURS = [(1, 'GND'), (2, '+5V'), (15, 'GND'), (16, '+5V'), (17, 'GND'), (18, '+VLED')]


def live_window():
    """从 health 取当前活窗口 id。

    2026-12-07 实测：不传 `--window` 时 `pour-fit --doc` 直接报
    `document.open failed: connector did not respond … No active document`
    （写板器重启 daemon 后 windowId 会变，默认目标就失效，见 K105/K148）。
    """
    try:
        r = subprocess.run(['easyeda', 'health'], capture_output=True, text=True,
                           encoding='utf-8', errors='replace', env=ENV, timeout=120)
        d = json.loads(r.stdout[r.stdout.find('{'):])
        # 2026-12-08：daemon v1.24.0 的 /health 把窗口放在**顶层 windows**，
        # `found.raw.windows` 恒为空数组（旧字段没同步）——只读旧字段会一直拿 None，
        # 于是 project open 报 "explicit --window and --project-uuid are required"。
        ws = d.get('windows') or ((d.get('found') or {}).get('raw') or {}).get('windows') or []
        if not ws:
            return None
        mine = [w for w in ws
                if 'BM1746N1' not in ((w.get('context') or {}).get('projectName') or '')]
        return (mine or ws)[0].get('windowId')
    except Exception:
        return None


WINDOW = None


def focus_eda():
    """把我们的 EDA 窗口提到前台。

    官方文档 pcb drc --help 明确：后台/被遮挡的窗口**永远跑不完 DRC 的画布重算**，
    超时后只能把它提到前台跑一次，**绝不能在循环里重试**（每次重试都会再压一次重算，
    最后就是白屏）。2026-12-08 实测：6 层铺铜板 DRC 用默认 60 s 超时 → 重试 → 白屏。
    """
    ps = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
                      '.tmp_focus.ps1')
    if not os.path.exists(ps):
        return
    try:
        subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                        '-File', ps], capture_output=True, timeout=30)
    except Exception:
        pass


def run(args, out=None, timeout=1800, attempts=2):
    global WINDOW
    if WINDOW is None:
        WINDOW = live_window() or ''
    if WINDOW and '--window' not in args and '--doc' in args:
        args = list(args) + ['--window', WINDOW]
    t0 = time.time()
    rc, so, se, txt = 1, '', '', ''
    for attempt in range(1, attempts + 1):
        try:
            r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                               encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
            rc, so, se = r.returncode, r.stdout, r.stderr
        except subprocess.TimeoutExpired as e:
            rc, so, se = 124, (e.stdout or ''), 'TIMEOUT'
        txt = so + ('\n' + se if se and se.strip() else '')
        if rc == 0 or attempt == attempts or 'did not respond' not in txt:
            break
        time.sleep(5)
        newwin = live_window()
        if not newwin:
            break
        WINDOW = newwin
        if '--window' in args:
            args[args.index('--window') + 1] = WINDOW
        else:
            args += ['--window', WINDOW]
    if out:
        open(out, 'w', encoding='utf-8').write(txt)
    return rc, txt, time.time() - t0


def jl(p):
    s = open(p, encoding='utf-8').read()
    i = s.find('{')
    if i < 0:
        raise ValueError('no json in ' + p)
    return json.JSONDecoder().raw_decode(s[i:])[0]


def drc_summary(path):
    d = jl(path)
    c = collections.Counter()
    nets = collections.Counter()

    # V4.1.126 的新口径：顶层直接给 counts / violations（violations 里带 rule、net）
    # V4.1.105 的旧口径：result 里嵌 errorType / explanation.errData
    if isinstance(d.get('counts'), dict):
        c.update({k: int(v) for k, v in d['counts'].items()})
        for v in d.get('violations') or []:
            if v.get('rule') == 'Connection Error':
                nets[v.get('net') or ((v.get('objs') or [''])[0])] += 1
        return dict(c), dict(nets)

    def walk(n):
        if isinstance(n, dict):
            et = n.get('errorType')
            if isinstance(et, str):
                c[et] += 1
                if et == 'Connection Error':
                    ex = n.get('explanation', {}).get('errData', {})
                    nets[ex.get('net') or ex.get('obj1')] += 1
            for v in n.values():
                walk(v)
        elif isinstance(n, list):
            for v in n:
                walk(v)
    walk(d.get('result'))
    return dict(c), dict(nets)


def main():
    pcb = sys.argv[1]
    outdir = sys.argv[2]
    proj = None
    skip_drc = '--skip-drc' in sys.argv
    for i, a in enumerate(sys.argv):
        if a == '--project':
            proj = sys.argv[i + 1]
    os.makedirs(outdir, exist_ok=True)
    tag = os.path.join(outdir, 'pour')
    rec = {'pcb': pcb, 'pours': []}
    focus_eda()
    common = ['--doc', pcb]
    if proj:
        common += ['--project', proj]
    if proj:
        # `project open` 不带 --doc，自己补 --window（daemon 重启后默认目标会失效）
        wargs = ['project', 'open', '--project-uuid', proj,
                 '--allow-discard-unsaved', '--skip-version-check']
        w = WINDOW or live_window()
        if w:
            wargs += ['--window', w]
        rc, so, dt = run(wargs, timeout=600)
        print(f'  project open rc={rc} {dt:.0f}s', flush=True)
    for layer, net in POURS:
        rc, so, dt = run(['pcb', 'pour-fit', '--net', net, '--layer', str(layer),
                          '--inset', '20'] + common, out=f'{tag}_L{layer}.json')
        info = {'layer': layer, 'net': net, 'rc': rc, 't': round(dt, 1)}
        try:
            a = jl(f'{tag}_L{layer}.json')
            info['ok'] = a.get('ok')
            info['points'] = len((a.get('result') or {}).get('polygon') or [])
        except Exception as e:
            info['parse'] = str(e)
            info['tail'] = so[-120:]
        rec['pours'].append(info)
        print(f"  L{layer} {net:6s} rc={rc} ok={info.get('ok')} {dt:.0f}s", flush=True)
    rc, so, dt = run(['pcb', 'pour-rebuild'] + common, out=f'{tag}_rebuild.json', timeout=2400)
    print(f'  rebuild rc={rc} {dt:.0f}s', flush=True)
    rc, so, dt = run(['pcb', 'save'] + common, out=f'{tag}_save.txt')
    print(f'  save rc={rc} {dt:.0f}s', flush=True)
    run(['doc', 'reload'] + common, out=f'{tag}_reload.txt', timeout=600)
    if skip_drc:
        print('  drc skipped (--skip-drc)', flush=True)
    else:
        # DRC 必须前台窗口 + 长超时 + **只跑一次**（官方 pcb drc --help 的要求）
        focus_eda()
        rc, so, dt = run(['pcb', 'drc', '--json', '--timeout', '900'] + common,
                         out=f'{tag}_drc.json', timeout=1200, attempts=1)
        try:
            rec['drc'], rec['drc_nets'] = drc_summary(f'{tag}_drc.json')
        except Exception as e:
            rec['drc'] = f'err {e}'
        print('  drc', rec.get('drc'), flush=True)
        if isinstance(rec.get('drc_nets'), dict):
            print('  connection nets',
                  sorted(rec['drc_nets'].items(), key=lambda t: -t[1])[:8], flush=True)
    json.dump(rec, open(tag + '_summary.json', 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from edalock import eda_lock
    with eda_lock(timeout=3600, tag='pour'):
        sys.exit(main())
