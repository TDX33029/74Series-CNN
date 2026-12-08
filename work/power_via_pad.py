#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""电源连通（焊盘内小过孔方案）：给每个未连的**电源 SMD 焊盘**在焊盘中心打 16/8 过孔。

为什么不用 BFS 走线 + 过孔（power_vias.py）：
  6 层铺铜把 L2 整层占成 +5V，背面 SOT-23 的 GND/+VLED 焊盘周围轨道密集，
  BFS 在 52 万格里只能摸到 144 格 ⇒ 46 块板有 1212 个脚找不到合法过孔位（实测）。
  而在焊盘中心直接打 **16 mil / 8 mil** 小孔，焊盘间距 24.6 mil > 8+5.98=13.98，
  间距合法；过孔与 +5V 铺铜的冲突由 `pour-rebuild` 回流解决（实测 Clearance 归零）。

流程（每板）：
  1. `pcb dump --include-copper`  → primitiveId → (net,x,y,layer)
  2. `pcb drc --json`             → 未连电源焊盘的 primitiveId
  3. 一次 `debug exec` 批量 `eda.pcb_PrimitiveVia.create(net,x,y,8,16)`
  4. `pour-rebuild` → `save` → `doc reload` → `drc`（前台 + 长超时 + 只跑一次）

usage:
  python work/power_via_pad.py B05A_POOL1_b1 [B06A_CONV2_b8 ...] [--dry] [--max 400]
"""
import json
import os
import subprocess
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
os.chdir(ROOT)
sys.path.insert(0, os.path.join(ROOT, 'work'))
sys.path.insert(0, os.path.join(ROOT, '.work_b05r_route_20261202'))
import groups as G                                            # noqa: E402
from edalock import eda_lock                                  # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
POWER = ('GND', '+5V', '+VLED')
OUT = os.path.join(ROOT, '.work_route_20261205/viapad')
FOCUS = os.path.join(ROOT, '.tmp_focus.ps1')
VIA_D, VIA_H = 16, 8


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def call(args, timeout=1800):
    r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                       encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
    return r.returncode, (r.stdout or '') + (r.stderr or '')


def jl(t):
    i = min([k for k in (t.find('{'), t.find('[')) if k >= 0] or [-1])
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(t[i:])[0]
    except Exception:
        return None


def window():
    rc, so = call(['health'], 60)
    d = jl(so) or {}
    ws = d.get('windows') or ((d.get('found') or {}).get('raw') or {}).get('windows') or []
    return ws[0]['windowId'] if ws else None


def focus():
    if os.path.exists(FOCUS):
        try:
            subprocess.run(['powershell', '-NoProfile', '-ExecutionPolicy', 'Bypass',
                            '-File', FOCUS], capture_output=True, timeout=30)
        except Exception:
            pass


def unconnected(drc):
    """未连的电源焊盘 primitiveId 列表（只取电力网）。"""
    r = (drc or {}).get('result') or drc or {}
    out = []
    for v in r.get('violations') or []:
        if v.get('rule') != 'Connection Error':
            continue
        if (v.get('net') or '') not in POWER:
            continue
        for o in (v.get('objs') or []):
            out.append(o)
    return out


def one(board, win, dry=False, maxn=400):
    g = board.rsplit('_b', 1)[0]
    proj = G.proj_of(g)
    no = int(board.rsplit('_b', 1)[1])
    pcb = G.docs(g)[no]['pcb']
    d = os.path.join(OUT, board)
    os.makedirs(d, exist_ok=True)
    base = ['--doc', pcb, '--project', proj, '--window', win]

    rc, so = call(['project', 'open', '--project-uuid', proj, '--window', win,
                   '--allow-discard-unsaved', '--skip-version-check'], 900)
    if not (jl(so) or {}).get('result'):
        raise RuntimeError('project open 失败')
    time.sleep(3)

    rc, so = call(['pcb', 'dump', '--include-copper'] + base, 1800)
    dump = jl(so)
    if not dump:
        raise RuntimeError('dump 失败 %s' % so[-120:])
    json.dump(dump, open(os.path.join(d, 'dump.json'), 'w', encoding='utf-8'),
              ensure_ascii=False)

    focus()
    rc, so = call(['pcb', 'drc', '--json', '--timeout', '900'] + base, 1200)
    drc = jl(so)
    if not drc:
        raise RuntimeError('drc 失败 %s' % so[-120:])
    json.dump(drc, open(os.path.join(d, 'drc_before.json'), 'w', encoding='utf-8'),
              ensure_ascii=False)
    miss = unconnected(drc)

    pad = {}
    for c in dump.get('components') or []:
        for p in c.get('pads') or []:
            pid = p.get('primitiveId')
            if pid:
                pad[pid] = p
    import power_vias as P
    obst = P.collect(dump)
    todo, skip = [], []
    for pid in miss:
        p = pad.get(pid)
        if not p:
            skip.append((pid, 'no-pad'))
            continue
        if int(p.get('layer') or 0) == 12:
            skip.append((pid, 'th'))
            continue
        x, y = float(p['x']), float(p['y'])
        net = p.get('net')
        # 先用真实间距模型自检：过孔(按 24/12 保守半径)与所有异网 pad/track/via 的间距
        if P._stitch_violations({'net': net, 'lines': [], 'vias': [(x, y)]}, obst):
            skip.append((pid, 'clr'))
            continue
        todo.append((net, x, y))
    todo = todo[:maxn]
    log('%s 未连电源脚 %d（可打孔 %d，跳过 %d）' % (board, len(miss), len(todo), len(skip)))
    if dry or not todo:
        return {'board': board, 'miss': len(miss), 'todo': len(todo), 'skip': len(skip),
                'dry': True}

    # 一次 exec 批量创建（K77：单发 CLI 太慢）
    js = 'const r=[];const pts=%s;for(const [n,x,y] of pts){try{const v=await eda.pcb_PrimitiveVia.create(n,x,y,%d,%d);r.push(v?1:0)}catch(e){r.push(-1)}}return r;' % (
        json.dumps(todo), VIA_H, VIA_D)
    rc, so = call(['debug', 'exec', '--timeout', '600', '--code', js] + base, 900)
    res = jl(so)
    made = len([x for x in (res or []) if x == 1]) if isinstance(res, list) else -1
    log('%s 打过孔 %d/%d rc=%s' % (board, made if made >= 0 else -1, len(todo), rc))

    call(['pcb', 'pour-rebuild'] + base, 2400)
    call(['pcb', 'save'] + base, 900)
    call(['doc', 'reload'] + base, 900)
    focus()
    rc, so = call(['pcb', 'drc', '--json', '--timeout', '900'] + base, 1200)
    drc2 = jl(so)
    if drc2:
        json.dump(drc2, open(os.path.join(d, 'drc_after.json'), 'w', encoding='utf-8'),
                  ensure_ascii=False)
    c = (drc2 or {}).get('counts') or ((drc2 or {}).get('result') or {}).get('counts') or {}
    left = len(unconnected(drc2)) if drc2 else -1
    rec = {'board': board, 'miss': len(miss), 'made': made, 'left': left, 'counts': c}
    log('%s 结果 %s' % (board, rec))
    return rec


def main():
    a = sys.argv[1:]
    dry = '--dry' in a
    maxn = 400
    if '--max' in a:
        maxn = int(a[a.index('--max') + 1])
    boards = [x for x in a if not x.startswith('--')]
    win = window()
    if not win:
        log('!! 没有 EDA 窗口')
        return 2
    log('window %s / %d 板' % (win, len(boards)))
    recs = []
    with eda_lock(timeout=14400, tag='viapad'):
        for b in boards:
            try:
                recs.append(one(b, win, dry, maxn))
            except Exception as e:
                log('%s FAIL %s' % (b, str(e)[:160]))
                recs.append({'board': b, 'error': str(e)[:160]})
    json.dump(recs, open(os.path.join(OUT, '_summary_%s.json' % time.strftime('%H%M%S')),
                         'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
