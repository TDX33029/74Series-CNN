#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""电源连通（方案 B 定稿）：内层条带铺铜 + 焊盘内 0.3 mm 过孔。

2026-12-08 实测链条：
  1) 背面 SMD 电源焊盘都在固定竖列上（+VLED x≈918/3627，GND 6 列，+5V 3 列）
  2) 目标内层的铺铜**没有覆盖这些列**（点 (3627,713) 不在任何 L18 +VLED fill 里），
     所以直接打孔接不到铜
  3) 在每个需要的层给这些列补**窄条带铺铜**，再在焊盘中心打 15.75/11.81 过孔
     ⇒ B05A_b1 实测 +VLED 未连 30 → 6（剩余是间距过近、预检跳过的）
  4) 用户 2026-12-08 把板规则最小过孔外径放宽到 0.4 mm，15.75 孔合法

每板流程：
  dump → 各网按 x 聚类 → 补条带铺铜（该网还没占用的层）→ rebuild →
  drc → 逐个未连电源焊盘预检(dod*hole 的 15.75/11.81) → 批量 exec 打孔 →
  rebuild → save → reload → drc → 删掉造成 Clearance 的孔 → 再验

usage:
  python work/power_strips_vias.py B05A_POOL1_b1 [--dry] [--no-drc-clean]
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
sys.path.insert(0, os.path.join(ROOT, '.work_b04r_route_20261202/scripts'))
import groups as G                                            # noqa: E402
from edalock import eda_lock                                  # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
OUT = os.path.join(ROOT, '.work_route_20261205/stripsvias')
FOCUS = os.path.join(ROOT, '.tmp_focus.ps1')
W, H = 3937.008, 3228.3465
INSET = 20.0
CLUSTER_GAP = 80.0
STRIP_PAD = 10.0
VIA_D, VIA_H = 15.75, 11.81        # 0.4 mm / 0.3 mm
NET_LAYERS = {'GND': (1, 15, 17), '+5V': (2, 16), '+VLED': (18,)}
ALL_INNER = (15, 16, 17, 18)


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


def l2_pads(dump, net):
    return [p for c in dump.get('components') or [] for p in c.get('pads') or []
            if (p.get('net') or '') == net and int(p.get('layer') or 0) == 2]


def columns(pads):
    if not pads:
        return []
    items = sorted((float(p['x']), float(p.get('width') or 10) / 2.0,
                    float(p['y']), float(p.get('height') or 10) / 2.0) for p in pads)
    groups, cur = [], [items[0]]
    for it in items[1:]:
        if it[0] - cur[-1][0] > CLUSTER_GAP:
            groups.append(cur)
            cur = [it]
        else:
            cur.append(it)
    groups.append(cur)
    out = []
    for g in groups:
        x0 = min(x - hw for x, hw, _y, _hh in g) - STRIP_PAD
        x1 = max(x + hw for x, hw, _y, _hh in g) + STRIP_PAD
        y0 = max(INSET + 30, min(y - hh for _x, _hw, y, hh in g) - STRIP_PAD)
        y1 = min(H - INSET - 30, max(y + hh for _x, _hw, y, hh in g) + STRIP_PAD)
        out.append((x0, y0, x1, y1, len(g)))
    return out


def points(b):
    x0, y0, x1, y1 = b
    return json.dumps([[round(x0, 2), round(y0, 2)], [round(x1, 2), round(y0, 2)],
                       [round(x1, 2), round(y1, 2)], [round(x0, 2), round(y1, 2)]])


def drc_run(base):
    focus()
    rc, so = call(['pcb', 'drc', '--json', '--timeout', '900'] + base, 1200)
    return jl(so)


def unconnected_power(drc, dump):
    r = (drc or {}).get('result') or drc or {}
    pad = {}
    for c in dump.get('components') or []:
        for p in c.get('pads') or []:
            pad[p.get('primitiveId')] = p
    out, seen = [], set()
    for v in r.get('violations') or []:
        if v.get('rule') != 'Connection Error':
            continue
        if (v.get('net') or '') not in NET_LAYERS:
            continue
        for o in v.get('objs') or []:
            p = pad.get(o)
            if not p or int(p.get('layer') or 0) == 12 or o in seen:
                continue
            seen.add(o)
            out.append(p)
    return out


def via_list(base):
    rc, so = call(['pcb', 'via-list'] + base, 900)
    d = jl(so) or {}
    return d.get('result', {}).get('vias') or []


def one(board, dry=False):
    g = board.rsplit('_b', 1)[0]
    proj = G.proj_of(g)
    pcb = G.docs(g)[int(board.rsplit('_b', 1)[1])]['pcb']
    win = window()
    d = os.path.join(OUT, board)
    os.makedirs(d, exist_ok=True)
    base = ['--doc', pcb, '--project', proj, '--window', win]
    rc, so = call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                   '--skip-version-check', '--window', win], 900)
    if not (jl(so) or {}).get('result'):
        raise RuntimeError('project open 失败')
    time.sleep(3)

    rc, so = call(['pcb', 'dump', '--include-copper'] + base, 1800)
    dump = jl(so)
    if not dump:
        raise RuntimeError('dump 失败')
    json.dump(dump, open(os.path.join(d, 'dump.json'), 'w', encoding='utf-8'),
              ensure_ascii=False)

    # 1) 条带铺铜：给每个网在它还没占用的内层补列
    have = {}
    for p in (dump.get('copper') or {}).get('pours') or []:
        have.setdefault(p.get('net'), set()).add(p.get('layer'))
    plan = []
    for net in ('GND', '+5V', '+VLED'):
        cols = columns(l2_pads(dump, net))
        used = have.get(net, set())
        layers = [L for L in ALL_INNER if L not in used] or list(used)[:1]
        for c in cols:
            for L in layers:
                plan.append({'net': net, 'layer': L, 'box': c[:4], 'pads': c[4]})
    log('%s 条带 %d 条: %s' % (board, len(plan),
                              [(p['net'], p['layer'], p['pads']) for p in plan][:10]))
    json.dump(plan, open(os.path.join(d, 'strips.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    if dry:
        return {'board': board, 'strips': len(plan), 'dry': True}

    for p in plan:
        call(['pcb', 'pour', '--net', p['net'], '--layer', str(p['layer']),
              '--points', points(p['box'])] + base, 900)
    call(['pcb', 'pour-rebuild'] + base, 2400)
    call(['pcb', 'save'] + base, 900)
    call(['doc', 'reload'] + base, 900)

    # 2) 预检 + 批量打孔
    import power_vias as P
    P.VIA_R = VIA_D / 2.0
    obst = P.collect(dump)
    targets = unconnected_power(drc_run(base), dump)
    todo, skip = [], []
    for p in targets:
        net, x, y = p.get('net'), float(p['x']), float(p['y'])
        if P._stitch_violations({'net': net, 'lines': [], 'vias': [(x, y)]}, obst):
            skip.append((net, x, y))
        else:
            todo.append([net, x, y])
    log('%s 未连电源脚 %d，可打孔 %d，预检跳过 %d'
        % (board, len(targets), len(todo), len(skip)))
    if not todo:
        return {'board': board, 'targets': len(targets), 'vias': 0, 'skip': len(skip)}

    js = ('const r=[];for(const [n,x,y] of %s){try{const v=await '
          'eda.pcb_PrimitiveVia.create(n,x,y,%s,%s);r.push(v?1:0)}catch(e){r.push(-1)}}return r;'
          % (json.dumps(todo), VIA_H, VIA_D))
    rc, so = call(['debug', 'exec', '--timeout', '600', '--code', js] + base, 900)
    res = jl(so)
    made = len([x for x in (res or []) if x == 1]) if isinstance(res, list) else -1
    log('%s 打孔 %s/%d' % (board, made, len(todo)))

    call(['pcb', 'pour-rebuild'] + base, 2400)
    call(['pcb', 'save'] + base, 900)
    call(['doc', 'reload'] + base, 900)
    drc = drc_run(base)

    # 3) 清掉造成 Clearance 的新孔
    vias = {v.get('primitiveId'): v for v in via_list(base)}
    bad = []
    for v in ((drc or {}).get('result') or drc or {}).get('violations') or []:
        if v.get('rule') != 'Clearance Error':
            continue
        for o in v.get('objs') or []:
            vv = vias.get(o)
            if vv and abs(float(vv.get('diameter') or 0) - VIA_D) < 0.6:
                bad.append(o)
    bad = sorted(set(bad))
    if bad:
        for i in range(0, len(bad), 20):
            call(['pcb', 'via-delete', '--ids', ','.join(bad[i:i + 20])] + base, 900)
        call(['pcb', 'pour-rebuild'] + base, 2400)
        call(['pcb', 'save'] + base, 900)
        call(['doc', 'reload'] + base, 900)
        drc = drc_run(base)
        log('%s 删掉冲突孔 %d 个后复验' % (board, len(bad)))

    r = (drc or {}).get('result') or drc or {}
    c = (drc or {}).get('counts') or r.get('counts') or {}
    left = len(unconnected_power(drc, dump))
    rec = {'board': board, 'targets': len(targets), 'made': made, 'skip': len(skip),
           'killed': len(bad), 'left': left, 'counts': c}
    log('%s 结果 %s' % (board, rec))
    json.dump(drc or {}, open(os.path.join(d, 'drc_final.json'), 'w', encoding='utf-8'),
              ensure_ascii=False)
    return rec


def main():
    a = sys.argv[1:]
    dry = '--dry' in a
    boards = [x for x in a if not x.startswith('--')]
    if not window():
        log('!! 无窗口')
        return 2
    recs = []
    with eda_lock(timeout=14400, tag='stripsvias'):
        for b in boards:
            try:
                recs.append(one(b, dry))
            except Exception as e:
                log('%s FAIL %s' % (b, str(e)[:160]))
                recs.append({'board': b, 'error': str(e)[:160]})
    p = os.path.join(OUT, '_summary_%s.json' % time.strftime('%H%M%S'))
    json.dump(recs, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log('汇总 -> %s' % p)
    for r in recs:
        log('  %s' % r)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
