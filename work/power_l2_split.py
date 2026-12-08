#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""L2 铺铜重排：把背面三路电源改成「竖条带」结构，免掉上千个过孔。

背景（2026-12-08 实测）：
  背面（L2）上的电源焊盘全部落在**固定的竖列**上，几乎没有一个例外：
    +VLED: x≈918 / 3627        +5V: x≈718 / 818 / 3518        GND: 375/518/618/3225/3363/3572
  而 L2 原来整层铺 +5V，于是 GND 和 +VLED 的 SMD 焊盘在 L2 上**没有同层铜**，
  只能打过孔到内层；偏偏 SOT-23 的 pad2 被 pad1/pad3 的出走线夹死，
  47 块板共 ~1944 个脚无孔可打（实测 BFS 可达格只有 174）。

做法（用户 2026-12-08 授权改铺铜结构）：
  1. 删掉 L2 的 +5V 整层铺铜
  2. L2 重建 GND 整层铺铜（背面 GND 焊盘就地连通）
  3. 按焊盘 x 聚类，给 +VLED / +5V 各画**竖条带铺铜**（宽度按焊盘宽度 + 余量）
  4. 每条带子补 1 个 16/8 过孔接内层同网（+VLED→L18，+5V→L16），带内就地连接
  5. pour-rebuild → save → reload → DRC（前台 + 长超时 + 一次）

usage:
  python work/power_l2_split.py B05A_POOL1_b1 [--dry] [--keep-v5]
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
OUT = os.path.join(ROOT, '.work_route_20261205/l2split')
FOCUS = os.path.join(ROOT, '.tmp_focus.ps1')
W, H = 3937.008, 3228.3465
INSET = 20.0
CLUSTER_GAP = 80.0     # 同网焊盘 x 间隔超过它就算另一列
STRIP_PAD = 8.0        # 条带到焊盘边缘的余量
VIA_D, VIA_H = 20, 12   # 板规则要求 外径≥19.7 / 内径≥11.8
TIER = {'+VLED': 18, '+5V': 16, 'GND': 17}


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


def pads_on_l2(dump, net):
    out = []
    for c in dump.get('components') or []:
        for p in c.get('pads') or []:
            if (p.get('net') or '') != net:
                continue
            if int(p.get('layer') or 0) != 2:
                continue
            out.append(p)
    return out


def clusters(pads):
    """按 x 聚类，返回 [(xmin,xmax,ymin,ymax,half_w)]（含焊盘自身宽度）。"""
    if not pads:
        return []
    items = sorted(((float(p['x']), float(p.get('width') or 10) / 2.0,
                     float(p['y']), float(p.get('height') or 10) / 2.0) for p in pads))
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
        y0 = min(y - hh for _x, _hw, y, hh in g) - STRIP_PAD
        y1 = max(y + hh for _x, _hw, y, hh in g) + STRIP_PAD
        out.append((x0, x1, y0, y1))
    return out


def strip(x0, x1, y0, y1):
    """条带保持竖列形态，两端留 40 mil 让相邻铺铜绕过去。"""
    y0 = max(INSET + 40, y0)
    y1 = min(H - INSET - 40, y1)
    return (x0, y0, x1, y1)


def rect_points(b):
    x0, y0, x1, y1 = b
    return json.dumps([[round(x0, 2), round(y0, 2)], [round(x1, 2), round(y0, 2)],
                       [round(x1, 2), round(y1, 2)], [round(x0, 2), round(y1, 2)]])


def strip_overlap(a, b):
    return not (a[2] <= b[0] or b[2] <= a[0])


def one(board, dry=False):
    g = board.rsplit('_b', 1)[0]
    proj = G.proj_of(g)
    pcb = G.docs(g)[int(board.rsplit('_b', 1)[1])]['pcb']
    d = os.path.join(OUT, board)
    os.makedirs(d, exist_ok=True)
    base = ['--doc', pcb, '--project', proj]

    rc, so = call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
                   '--skip-version-check', '--window', window()], 900)
    if not (jl(so) or {}).get('result'):
        raise RuntimeError('project open 失败')
    time.sleep(3)

    rc, so = call(['pcb', 'dump', '--include-copper'] + base, 1800)
    dump = jl(so)
    if not dump:
        raise RuntimeError('dump 失败')
    json.dump(dump, open(os.path.join(d, 'dump.json'), 'w', encoding='utf-8'),
              ensure_ascii=False)

    # 计划：+VLED / +5V 条带
    plan = []
    for net in ('+VLED', '+5V'):
        for bx0, bx1, by0, by1 in clusters(pads_on_l2(dump, net)):
            sel = [p for p in pads_on_l2(dump, net)
                   if bx0 - 1 <= float(p['x']) <= bx1 + 1 and by0 - 1 <= float(p['y']) <= by1 + 1]
            ns = len(sel)
            b = strip(bx0, bx1, by0, by1)
            plan.append({'net': net, 'box': b, 'pads': ns})
    # 冲突检查（条带之间不许横向重叠）
    bad = []
    for i in range(len(plan)):
        for j in range(i + 1, len(plan)):
            if plan[i]['net'] != plan[j]['net'] and strip_overlap(plan[i]['box'], plan[j]['box']):
                bad.append((plan[i]['net'], plan[j]['net'], plan[i]['box'], plan[j]['box']))
    log('%s 条带计划: %s' % (board, [(p['net'], [round(v) for v in p['box']], p['pads'])
                                    for p in plan]))
    if bad:
        log('%s !! 条带冲突 %s' % (board, bad[:2]))
    json.dump(plan, open(os.path.join(d, 'plan.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    if dry:
        return {'board': board, 'dry': True, 'strips': len(plan)}

    # 1) 删 L2 上的 +5V 整层铺铜
    rc, so = call(['pcb', 'pour-list'] + base, 600)
    pl = jl(so)
    rows = pl if isinstance(pl, list) else (pl or {}).get('pours') or \
        ((pl or {}).get('result') or {}).get('pours') or []
    kill = [p.get('primitiveId') or p.get('id') for p in rows
            if p.get('layer') == 2]
    kill = [k for k in kill if k]
    if kill:
        rc, so = call(['pcb', 'pour-delete', '--ids', ','.join(kill)] + base, 900)
        log('%s 删除 L2 +5V 铺铜 %d 个 rc=%s' % (board, len(kill), rc))
    else:
        log('%s L2 未找到 +5V 铺铜（可能已删）' % board)

    # 2) 条带先画（同层先画先填，后画的会被裁掉）
    for p in plan:
        rc, so = call(['pcb', 'pour', '--net', p['net'], '--layer', '2',
                       '--points', rect_points(p['box'])] + base, 900)
        log('%s L2 %s 条带 %s rc=%s' % (board, p['net'], [round(v) for v in p['box']], rc))
        time.sleep(1)

    # 3) L2 GND 整层（最后画，让它绕开条带）
    rc, so = call(['pcb', 'pour', '--net', 'GND', '--layer', '2',
                   '--points', rect_points((INSET, INSET, W - INSET, H - INSET))] + base, 900)
    log('%s L2 GND 整层 rc=%s' % (board, rc))

    call(['pcb', 'pour-rebuild'] + base + ['--window', window()], 2400)
    call(['pcb', 'save'] + base + ['--window', window()], 900)
    call(['doc', 'reload'] + base + ['--window', window()], 900)

    # 4) 每条带 1 个过孔接内层同网
    import router_v18 as R
    import power_vias as P
    R.VIA_D = float(VIA_D)
    R.VIA_R = VIA_D / 2.0
    R.VIA_PAD_INFLATE = 14.0
    R.VIA_PAD_OWN_INFLATE = 14.0
    R.VIA_TRK_INFLATE = 17.0
    P.VIA_R = VIA_D / 2.0
    m = R.build_masks(R.Model(os.path.join(d, 'dump.json')))
    obst = P.collect(dump)
    made = 0
    for p in plan:
        x0, y0, x1, y1 = p['box']
        cx = (x0 + x1) / 2.0
        spot = None
        y = y0 + 30
        while y < y1 - 30:
            cand = (cx, y)
            if not P._stitch_violations({'net': p['net'], 'lines': [], 'vias': [cand]}, obst):
                spot = cand
                break
            y += 13.0
        if not spot:
            log('%s !! %s 条带找不到过孔位' % (board, p['net']))
            continue
        rc, so = call(['pcb', 'via', '--x', '%.2f' % spot[0], '--y', '%.2f' % spot[1],
                       '--net', p['net'], '--diameter', str(VIA_D), '--hole', str(VIA_H)]
                      + base + ['--window', window()], 300)
        made += 1
        log('%s %s 条带过孔 @(%.1f,%.1f) rc=%s' % (board, p['net'], spot[0], spot[1], rc))

    call(['pcb', 'pour-rebuild'] + base + ['--window', window()], 2400)
    call(['pcb', 'save'] + base + ['--window', window()], 900)
    call(['doc', 'reload'] + base + ['--window', window()], 900)
    focus()
    rc, so = call(['pcb', 'drc', '--json', '--timeout', '900'] + base + ['--window', window()], 1200)
    drc = jl(so) or {}
    json.dump(drc, open(os.path.join(d, 'drc_after.json'), 'w', encoding='utf-8'),
              ensure_ascii=False)
    c = drc.get('counts') or {}
    nets = {}
    for v in drc.get('violations') or []:
        if v.get('rule') == 'Connection Error':
            nets[v.get('net')] = nets.get(v.get('net'), 0) + 1
    rec = {'board': board, 'strips': len(plan), 'vias': made, 'counts': c,
           'conn_nets': nets}
    log('%s 结果 %s' % (board, rec))
    return rec


def main():
    a = sys.argv[1:]
    dry = '--dry' in a
    boards = [x for x in a if not x.startswith('--')]
    win = window()
    if not win:
        log('!! 无窗口')
        return 2
    recs = []
    with eda_lock(timeout=14400, tag='l2split'):
        for b in boards:
            try:
                recs.append(one(b, dry))
            except Exception as e:
                log('%s FAIL %s' % (b, str(e)[:160]))
                recs.append({'board': b, 'error': str(e)[:160]})
    p = os.path.join(OUT, '_summary_%s.json' % time.strftime('%H%M%S'))
    json.dump(recs, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log('汇总 -> %s' % p)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
