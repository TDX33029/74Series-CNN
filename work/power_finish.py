#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""电源收尾 v3：精确几何 + 焊盘内小过孔 / 短逃逸线。

2026-12-08 的关键发现：
  `power_vias._stitch_violations` 把 45° 斜线当**轴对齐包围盒**，一条 226×226 的
  斜线 bbox 会把整块区域判成禁区 ⇒ 「26 个 GND 脚打不了孔」绝大多数是假阳性。
  用精确点/线段/矩形距离复算，同一批点 8/10 直接合法。

每脚三级策略（全部按真实几何自检）：
  A 焊盘中心打 15.75/11.81 过孔（用户放宽规则后合法）
  B 从焊盘引 6 mil 短逃逸线（4 方向 × 40~140 mil），线端打孔
  C 仍不行就报出来（交给下一轮/用户）

写铜一律 `pcb track` / `pcb via`，不碰 plan-apply。

usage:
  python work/power_finish.py B05A_POOL1_b1 [--dry] [--rounds 2]
"""
import json
import os
import re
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
import exact_clr as E
import fills                                         # noqa: E402

ENV = dict(os.environ, MSYS_NO_PATHCONV='1')
OUT = os.path.join(ROOT, '.work_route_20261205/finish')
FOCUS = os.path.join(ROOT, '.tmp_focus.ps1')
POWER = ('GND', '+5V', '+VLED')
EDA_LAYERS = [1, 2, 15, 16, 17, 18]
VIA_D, VIA_H = 15.75, 11.81
MARGIN = float(os.environ.get('POWER_MARGIN') or 0.8)
# 板框限制：默认 0..3937 × 0..3228，但**有些板的资料原点在下方**（y 为负，
# 例如 B03-1 实测 outline y∈[-3228.35, 0]）。写死范围会让所有候选点都判越界，
# 于是 plan_pad 一路退到 BFS 生成垃圾线（B03-1 因此往 GND 焊盘上画了根 +5V 线）。
BOUNDS = [0.0, 0.0, 3937.008, 3228.3465]
NO_LINK = os.environ.get('POWER_NO_LINK') == '1'   # 禁掉 link/BFS（它们只写线不写孔）


def set_bounds(raw):
    """按现场 outline 设板框范围（支持 y 为负的资料原点）。"""
    global BOUNDS
    ol = (raw or {}).get('outline') or {}
    b = ol.get('centerlineBBox') or ol.get('bbox') or {}
    try:
        x0, y0 = float(b['minX']), float(b['minY'])
        x1, y1 = float(b['maxX']), float(b['maxY'])
    except Exception:
        BOUNDS = [0.0, 0.0, 3937.008, 3228.3465]
        return BOUNDS
    if x1 - x0 < 1000 or y1 - y0 < 1000:
        BOUNDS = [0.0, 0.0, 3937.008, 3228.3465]
    else:
        BOUNDS = [x0, y0, x1, y1]
    log('板框范围 x[%.1f..%.1f] y[%.1f..%.1f]' % (BOUNDS[0], BOUNDS[2], BOUNDS[1], BOUNDS[3]))
    return BOUNDS


def _inb(x, y, m=20.0):
    return (BOUNDS[0] + m <= x <= BOUNDS[2] - m) and (BOUNDS[1] + m <= y <= BOUNDS[3] - m)

# 规划余量（实测规则按 6.0 mil 判）
PLANE = {'GND': (1, 15, 17), '+5V': (2, 16), '+VLED': (18,)}
FILLS = []        # 本板材料化铺铜岛（fills.load），判断「孔/线端到底有没有铜」
MAIN = {}         # (net,layer) → 该网最大的那块铜（只有连到主体才算真连通）
PEERS = []        # 本板全部电源焊盘（link_to_pad 用）
UNCONN = set()    # 本板仍未连通的焊盘 suf 集合
DIRS = ((0, 1), (0, -1), (1, 0), (-1, 0))
LENS = (40, 55, 70, 90, 110, 140)


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def call(args, timeout=1200):
    try:
        r = subprocess.run(['easyeda'] + args, capture_output=True, text=True,
                           encoding='utf-8', errors='replace', env=ENV, timeout=timeout)
        return r.returncode, (r.stdout or '') + (r.stderr or '')
    except subprocess.TimeoutExpired:
        return -9, 'timeout'


def jl(t):
    i = min([k for k in (t.find('{'), t.find('[')) if k >= 0] or [-1])
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(t[i:])[0]
    except Exception:
        return None


def window():
    ew = os.environ.get('EDA_WINDOW')
    if ew:
        return ew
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


def drc_ok(d):
    """DRC 必须**真跑成**：有 JSON 且带 counts/violations 键。

    2026-12-08 血的教训：`B06A_CONV2_b2` 的复验 DRC 返回 None，
    `power_pads(None)` 得到空表 ⇒ 被当成「74 个脚全连通」，实际一个都没通（K81 复发）。
    """
    if not isinstance(d, dict):
        return False
    for src in (d, d.get('result') or {}):
        if isinstance(src, dict) and ('counts' in src or 'violations' in src):
            return True
    return False


def drc_run(base, tries=3):
    focus()
    for i in range(tries):
        rc, so = call(['pcb', 'drc', '--json', '--timeout', '900'] + base, 1200)
        d = jl(so)
        if drc_ok(d):
            return d
        log('  !! DRC 无有效输出（第 %d 次）rc=%s %s'
            % (i + 1, rc, (so or '')[-120:].replace('\n', ' ')))
        time.sleep(5)
        focus()
    return None


def save_ok(base, tries=3):
    """必须确认落盘：窗口抖动时 save 会静默失败，下次 project open 就丢改动。"""
    for i in range(tries):
        rc, so = call(['pcb', 'save'] + base, 900)
        if rc == 0 and 'saved' in (so or '').lower():
            return True
        log('  !! save 失败（第 %d 次）rc=%s %s' % (i + 1, rc, (so or '')[-100:].replace('\n', ' ')))
        time.sleep(3)
    return False


def conn_nets(drc):
    out = {}
    for v in ((drc or {}).get('result') or drc or {}).get('violations') or []:
        if v.get('rule') == 'Connection Error':
            n = v.get('net') or '?'
            out[n] = out.get(n, 0) + 1
    return out


def power_pads(drc, dump):
    pads = {}
    for c in dump.get('components') or []:
        for p in c.get('pads') or []:
            pads[p.get('primitiveId')] = (c.get('designator'), p)
    out, seen = [], set()
    for v in ((drc or {}).get('result') or drc or {}).get('violations') or []:
        if v.get('rule') != 'Connection Error':
            continue
        if (v.get('net') or '') not in POWER:
            continue
        for o in v.get('objs') or []:
            t = pads.get(o)
            if not t or o in seen:
                continue
            des, p = t
            seen.add(o)
            out.append({'net': p.get('net'), 'x': float(p['x']), 'y': float(p['y']),
                        'layer': int(p.get('layer') or 0),
                        'hw': float(p.get('width') or 10) / 2.0,
                        'hh': float(p.get('height') or 10) / 2.0,
                        'suf': '%s_%s' % (des, p.get('padNumber'))})
    return out


def _area(r):
    s = 0.0
    for i in range(len(r)):
        x1, y1 = r[i]
        x2, y2 = r[(i + 1) % len(r)]
        s += x1 * y2 - x2 * y1
    return abs(s) / 2.0


def build_main():
    """每 (net,layer) 找出最大的一块铜 —— 只有落到这块上才算「连到主体」。

    2026-12-08 b2：L18 被 488 条信号线切成 5 块，焊盘所在碎片与主体不通，
    「几何上在铺铜里」不等于「电气上连到主体」（K181）。
    """
    MAIN.clear()
    for (n, L, rings, _bb) in FILLS:
        if not rings:
            continue
        big = max(rings, key=_area)
        k = (n, L)
        # 存整条目的全部环(外环+避让孔): pour_ok 必须按奇偶规则判实体铜,
        # 只看外环会把焊盘避让空洞里的点误判为"在铜里"(B06b6 TH脚实测)。
        if k not in MAIN or _area(big) > _area(max(MAIN[k], key=_area)):
            MAIN[k] = rings


def pour_ok(net, x, y, layer=None):
    """该点是否落在该网的**材料化铜**里（layer=None ⇒ 任一平面层都算）。

    2026-12-08 b2 血泪：过孔几何合法 ≠ 电气连通。孔打在铺铜被裁掉的空档里，
    DRC 依然报「未连」。只有 fills（poured-list）能说明「这里到底有没有铜」。
    """
    if not FILLS:
        return True                      # 没有铺铜数据时退回旧行为
    for L in ([layer] if layer else PLANE.get(net, ())):
        rings = MAIN.get((net, L))
        try:
            if rings is not None:
                hit = False
                for ring in rings:
                    if fills._in_ring(ring, x, y):
                        hit = not hit
                if hit:
                    return True
        except Exception:
            return True
    return False


def all_power_pads(dump):
    out = []
    for c in dump.get('components') or []:
        for p in c.get('pads') or []:
            if (p.get('net') or '') not in POWER:
                continue
            try:
                out.append({'net': p.get('net'), 'x': float(p['x']), 'y': float(p['y']),
                            'layer': int(p.get('layer') or 0),
                            'suf': '%s_%s' % (c.get('designator'), p.get('padNumber'))})
            except Exception:
                continue
    return out


def inpad_via(dd, pad):
    """在焊盘范围内找一个合法过孔位（中心不行就沿盘面偏移）。

    2026-12-08：DIP 电源脚是通孔焊盘，孔与孔之间要 11.8 mil，正中心打孔永远违规；
    但焊盘是 68.9×55.1 的椭圆，把过孔放到**盘边**（离钻孔 ≥33.5 mil）既合法
    又能与盘铜相切连通。SMD 小盘同理可以偏 6~10 mil 躲开贴边信号线。
    """
    net, x, y = pad['net'], pad['x'], pad['y']
    hw = pad.get('hw') or 12.8
    hh = pad.get('hh') or 19.7
    cands = [(0.0, 0.0)]
    step = 4.0
    n = int(max(hw, hh) / step)
    for i in range(1, n + 1):
        r = i * step
        cands += [(r, 0), (-r, 0), (0, r), (0, -r),
                  (r, r), (-r, r), (r, -r), (-r, -r)]
    for (dx, dy) in cands:
        px, py = x + dx, y + dy
        if abs(dx) > hw + 6 or abs(dy) > hh + 6:
            continue
        if E.via_bad(dd, net, px, py, extra=MARGIN):
            continue
        if not pour_ok(net, px, py):
            continue
        return (px, py)
    return None


def link_to_pad(dd, pad, span=220.0):
    """把打不了孔的焊盘接到**同网另一个已连通焊盘**上（一条短线，不需要新孔）。

    2026-12-08：b2 的 SOT-23 电源脚 21.3mil 见方，被同坐标异层信号线穿过，
    盘内没有合法孔位、四向逃逸也被邻脚封死；但它同网的邻脚/相邻 LED 焊盘是通的，
    直连过去即可。只接受「目标焊盘不在未连清单里」的候选，避免连成一串死岛。
    """
    net, x, y, lay = pad['net'], pad['x'], pad['y'], pad['layer']
    self_suf = pad.get('suf')
    th = lay == 12
    layers = (1, 2) if th else [lay]
    best = None
    for q in PEERS:
        if q['net'] != net or q['suf'] == self_suf or q['suf'] in UNCONN:
            continue
        qth = q['layer'] == 12
        ok_layers = [L for L in layers if qth or q['layer'] == L]
        if not ok_layers:
            continue
        dist = ((q['x'] - x) ** 2 + (q['y'] - y) ** 2) ** 0.5
        if dist < 1 or dist > span:
            continue
        for L in ok_layers:
            paths = [[(x, y), (q['x'], q['y'])]]
            # 直线被挡时再试 L 形（先横后竖 / 先竖后横）
            paths += [[(x, y), (q['x'], y), (q['x'], q['y'])],
                      [(x, y), (x, q['y']), (q['x'], q['y'])]]
            # 再试 Z 形：中间横移/竖移 k mil 绕开挡路的异网铜
            for k in (20, 30, 45, 60, 80):
                paths += [[(x, y), (x - k, y), (x - k, q['y']), (q['x'], q['y'])],
                          [(x, y), (x + k, y), (x + k, q['y']), (q['x'], q['y'])],
                          [(x, y), (x, y - k), (q['x'], y - k), (q['x'], q['y'])],
                          [(x, y), (x, y + k), (q['x'], y + k), (q['x'], q['y'])]]
            got = None
            for path in paths:
                segs, good = [], True
                for i in range(len(path) - 1):
                    (ax, ay), (bx, by) = path[i], path[i + 1]
                    if E.seg_bad(dd, net, L, ax, ay, bx, by, extra=MARGIN):
                        good = False
                        break
                    segs.append({'Layer': L, 'X1': ax, 'Y1': ay, 'X2': bx, 'Y2': by})
                if good:
                    got = segs
                    break
            if got is not None:
                if best is None or dist < best[0]:
                    best = (dist, got)
                break
    return best[1] if best else None


def plan_pad(dd, pad):
    """返回 (lines, vias, how)。

    注意：**板上没有材料化铺铜时（FILLS 为空）不许用 link / BFS 绕行**。
    这两条策略是「把线端接到同网铺铜」，没有铺铜就等于画悬空线：
    B03-1 实测因此往 GND 焊盘上画了一根 +5V 线（Clearance 0 → 1）。
    """
    net, x, y, lay = pad['net'], pad['x'], pad['y'], pad['layer']
    th = lay == 12
    sp = inpad_via(dd, pad)
    if sp:
        return [], [(sp[0], sp[1])], 'inpad'
    layers = (1, 2) if th else ([1] if lay == 1 else [2])
    best = None
    for L in layers:
        for (dx, dy) in DIRS:
            for ln in LENS:
                ex, ey = x + dx * ln, y + dy * ln
                if not _inb(ex, ey):
                    continue
                if E.seg_bad(dd, net, L, x, y, ex, ey, extra=MARGIN):
                    continue
                if E.via_bad(dd, net, ex, ey, extra=MARGIN):
                    continue
                if not pour_ok(net, ex, ey):
                    continue
                sc = E.room(dd, net, L, ex, ey)
                if best is None or sc > best[0]:
                    best = (sc, [{'Layer': L, 'X1': x, 'Y1': y, 'X2': ex, 'Y2': ey}],
                            [(ex, ey)], 'escape')
    if best:
        return best[1], best[2], best[3]
    # 退一步（b2 专项）：连到**同网另一个已经连通的焊盘**。
    # 一个焊盘打不了孔，但它的同网邻脚（比如同一颗 SOT-23 的另一个脚、
    # 或旁边的 LED 焊盘）可能早就通了；直接拉一条短线过去即可，不需要新孔。
    lk = link_to_pad(dd, pad)
    if lk:
        return lk, [], 'padlink'
    # 再退一步：只求「线端接同网铺铜」，不要过孔。
    # 必须走在**该网自己的平面层**上（GND L1/L15/L17、+5V L2/L16、+VLED L18），
    # 走 L1 接 GND 铺铜是没有意义的（b2 的 4 个 +5V TH 脚就是这么白写的）。
    PLANE = {'GND': (1, 15, 17), '+5V': (2, 16), '+VLED': (18,)}
    if (net == '+5V' or th) and FILLS and not NO_LINK:
        best = None
        for L in PLANE.get(net, layers):
            for (dx, dy) in DIRS:
                for ln in LENS:
                    ex, ey = x + dx * ln, y + dy * ln
                    if not _inb(ex, ey):
                        continue
                    if E.seg_bad(dd, net, L, x, y, ex, ey, extra=MARGIN):
                        continue
                    if not pour_ok(net, ex, ey, layer=L):
                        continue
                    sc = E.room(dd, net, L, ex, ey)
                    if best is None or sc > best[0]:
                        best = (sc, [{'Layer': L, 'X1': x, 'Y1': y, 'X2': ex, 'Y2': ey}],
                                [], 'link')
        if best:
            return best[1], best[2], best[3]
    # 最后：绕行搜索（BFS）找一条到合法孔位的折线（同样必须有铺铜才可用）
    if FILLS and not NO_LINK:
        ep = escape_path(dd, pad, radius=(600.0 if net == '+VLED' else
                                          (900.0 if th else 300.0)))
        if ep:
            return ep
    return [], [], 'fail'


def _local_model(dd, x, y, r):
    """把 dd 裁成焊盘周围 r mil 的迷你模型（BFS 用，避免每步遍历全板）。"""
    bx0, by0, bx1, by1 = x - r, y - r, x + r, y + r
    d2 = {'tracks': [], 'pads': [], 'vias': [], 'holes': [], 'box': dd['box']}
    for t in dd['tracks']:
        if max(min(t[2], t[4]), bx0) <= min(max(t[2], t[4]), bx1) and \
                max(min(t[3], t[5]), by0) <= min(max(t[3], t[5]), by1):
            d2['tracks'].append(t)
    for p in dd['pads']:
        if bx0 <= p[2] <= bx1 and by0 <= p[3] <= by1:
            d2['pads'].append(p)
    for v in dd['vias']:
        if bx0 <= v[1] <= bx1 and by0 <= v[2] <= by1:
            d2['vias'].append(v)
    for h in dd['holes']:
        if bx0 <= h[1] <= bx1 and by0 <= h[2] <= by1:
            d2['holes'].append(h)
    return d2


def escape_path(dd, pad, radius=240.0, step=10.0):
    """BFS 找一条「焊盘 → 合法孔位」的折线（绕开挡路的邻脚/信号线）。

    2026-12-08 b2 实战：122mil 节距的 SOT-23 阵里，直线四个方向都被邻脚焊盘
    和信号线封死，但绕一步（左移 60 + 上移 122）就通了。直线候选看的是
    「这个方向上 40~140mil 有没有孔位」，绕行必须靠搜索。
    """
    net, x0, y0, lay = pad['net'], pad['x'], pad['y'], pad['layer']
    th = lay == 12
    # 通孔焊盘：在该网自己的**平面层**上找路（L1 上够不到 +5V 平面，K181）
    layers = tuple(PLANE.get(net, (1, 2))) if th else [lay]
    d2 = _local_model(dd, x0, y0, radius + step)
    n = int(radius / step)
    for L in layers:
        start = (0, 0)
        seen = {start}
        q = [start]
        prev = {start: None}
        best = None
        while q:
            cur = q.pop(0)
            cx, cy = x0 + cur[0] * step, y0 + cur[1] * step
            if cur != start and not E.via_bad(d2, net, cx, cy, extra=MARGIN)                     and pour_ok(net, cx, cy):
                best = cur
                break
            if abs(cur[0]) >= n or abs(cur[1]) >= n:
                continue
            for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1),
                           (1, 1), (1, -1), (-1, 1), (-1, -1)):
                nb = (cur[0] + dx, cur[1] + dy)
                if nb in seen or abs(nb[0]) > n or abs(nb[1]) > n:
                    continue
                nx, ny = x0 + nb[0] * step, y0 + nb[1] * step
                if E.seg_bad(d2, net, L, cx, cy, nx, ny, extra=MARGIN):
                    continue
                seen.add(nb)
                prev[nb] = cur
                q.append(nb)
        if not best:
            continue
        # 回溯 + 合并共线段
        path = []
        c = best
        while c is not None:
            path.append((x0 + c[0] * step, y0 + c[1] * step))
            c = prev[c]
        path.reverse()
        pts = [path[0]]
        for i in range(1, len(path) - 1):
            a, b, cc = pts[-1], path[i], path[i + 1]
            if (abs(b[0] - a[0]) > 1e-6 and abs(b[1] - a[1]) > 1e-6) or \
                    (b[0] - a[0]) * (cc[1] - b[1]) != (b[1] - a[1]) * (cc[0] - b[0]):
                pts.append(b)
        pts.append(path[-1])
        lines = [{'Layer': L, 'X1': pts[i][0], 'Y1': pts[i][1],
                  'X2': pts[i + 1][0], 'Y2': pts[i + 1][1]} for i in range(len(pts) - 1)]
        return lines, [pts[-1]], 'path'
    return None


def add_to_model(dd, net, lines, vias):
    for ln in lines:
        dd['tracks'].append((net, int(ln['Layer']), ln['X1'], ln['Y1'], ln['X2'], ln['Y2'], 6.0))
    for (vx, vy) in vias:
        dd['vias'].append((net, vx, vy, VIA_D))
        # 必须同时登记钻孔：否则同一轮里两个焊盘会打到同一个点上，
        # 复验就报 Hole to Hole distance 0（B07A_b2 / B10A_b2 实测）
        dd['holes'].append((net, vx, vy, VIA_H))


def write_copper(base, plans, dry=False):
    nl = nv = 0
    for e in plans:
        net = e['net']
        for ln in e['lines']:
            if dry:
                nl += 1
                continue
            rc, so = call(['pcb', 'track', '--x1', '%.2f' % ln['X1'], '--y1', '%.2f' % ln['Y1'],
                           '--x2', '%.2f' % ln['X2'], '--y2', '%.2f' % ln['Y2'],
                           '--layer', str(ln['Layer']), '--net', net, '--width', '6'] + base, 300)
            if rc == 0:
                nl += 1
            else:
                log('  track 失败 %s L%s %s' % (net, ln['Layer'], so[-100:].replace('\n', ' ')))
        for v in e['vias']:
            if dry:
                nv += 1
                continue
            rc, so = call(['pcb', 'via', '--x', '%.2f' % v[0], '--y', '%.2f' % v[1],
                           '--net', net, '--diameter', str(VIA_D), '--hole', str(VIA_H)]
                          + base, 300)
            if rc == 0:
                nv += 1
            else:
                log('  via 失败 %s (%s,%s) %s' % (net, v[0], v[1], so[-100:].replace('\n', ' ')))
    return nl, nv


REQUIRED_POURS = ((1, 'GND'), (2, '+5V'), (15, 'GND'), (16, '+5V'), (17, 'GND'), (18, '+VLED'))


def ensure_pours(base, board):
    """缺哪一层就补哪一层（F1 层分配）。已有的一律不动，避免重复铺铜。"""
    rc, so = call(['pcb', 'pour-list'] + base, 900)
    rows = (jl(so) or {}).get('result', {}).get('pours') or []
    have = {(int(r.get('layer') or 0), r.get('net')) for r in rows}
    miss = [(L, n) for (L, n) in REQUIRED_POURS if (L, n) not in have]
    if not miss:
        return 0
    log('%s 补铺铜 %s' % (board, miss))
    for (L, n) in miss:
        rc, so = call(['pcb', 'pour-fit', '--net', n, '--layer', str(L), '--inset', '20']
                      + base, 900)
        log('   L%s %s rc=%s' % (L, n, rc))
    call(['pcb', 'pour-rebuild'] + base, 2400)
    call(['pcb', 'save'] + base, 900)
    call(['doc', 'reload'] + base, 900)
    return len(miss)


def kill_orphan_vias(base, drc, board):
    """删掉「自己一个孤零零、谁也不连」的电源过孔（DRC 明确报 disconnected）。

    这些是早期电源缝合留下的死孔：不导电、不短路，只是让 DRC 表里多十几条
    「未连」，掩盖真正还差哪几个脚。
    """
    ids = []
    for v in ((drc or {}).get('result') or drc or {}).get('violations') or []:
        if v.get('rule') != 'Connection Error':
            continue
        if (v.get('net') or '') not in POWER or v.get('objType') != 'Via':
            continue
        for o in v.get('objs') or []:
            ids.append(o)
    ids = sorted(set(i for i in ids if i))
    if not ids:
        return 0
    for i in range(0, len(ids), 20):
        rc, so = call(['pcb', 'via-delete', '--ids', ','.join(ids[i:i + 20])] + base, 900)
        log('   orphan via delete %d rc=%s' % (len(ids[i:i + 20]), rc))
    call(['pcb', 'pour-rebuild'] + base, 2400)
    call(['pcb', 'save'] + base, 900)
    call(['doc', 'reload'] + base, 900)
    log('%s 清掉孤立电源过孔 %d 个' % (board, len(ids)))
    return len(ids)



def _find_via_rule(obj):
    """在 config get 的 JSON 里找到含 viaOuterdiameterMin 的那条规则，返回 (editName, 值)。"""
    if isinstance(obj, dict):
        if 'viaOuterdiameterMin' in obj:
            name = obj.get('editName') or obj.get('name')
            try:
                return name, float(obj['viaOuterdiameterMin'])
            except Exception:
                return name, None
        for v in obj.values():
            r = _find_via_rule(v)
            if r:
                return r
    elif isinstance(obj, list):
        for v in obj:
            r = _find_via_rule(v)
            if r:
                return r
    return None


def ensure_via_rule(base, board):
    """把最小过孔外径写到 0.4mm（0.3mm 孔），并按**读回值**决定本板孔尺寸。

    2026-12-08：早先只按 `--dry-run` 的 changes 判断，返回里没这个键 ⇒ 一次没写；
    B05A_POOL1_b2 因此报 11 个 Physical Error（15.8 < 19.7）。
    规则名也不一定叫 viaSize（有些板是厂能力预设的副本），必须从 config get 里现查。
    """
    rc, so = call(['pcb', 'config', 'get'] + base, 900)
    name, val = (None, None)
    d = jl(so)
    if d:
        r = _find_via_rule(d)
        if r:
            name, val = r
    name = name or 'viaSize'
    if val is None or val > 0.45:
        call(['pcb', 'config', 'via', '--name', name, '--min-outer', '0.4',
              '--min-hole', '0.3', '--unit', 'mm'] + base, 300)
        rc2, so2 = call(['pcb', 'config', 'get'] + base, 900)
        d2 = jl(so2)
        r2 = _find_via_rule(d2) if d2 else None
        val = r2[1] if r2 else None
        if r2 and r2[0]:
            name = r2[0]
    if val is not None and val <= 0.45:
        log('%s 过孔规则 %s minOuter=%.4fmm → 用 15.75/11.81' % (board, name, val))
        return 15.75, 11.81
    log('%s !! 过孔规则仍未生效（%s=%s）→ 退回 19.685/11.81' % (board, name, val))
    return 19.685, 11.81


def resolve(board):
    """板名 → (proj, pcb)。

    2026-12-08 起优先查 `board_docs.json`（status_live 现场读出的工程+PCB uuid，
    覆盖 73 块）；其次 `_bN` 命名规则；最后 q4_resume。
    原因：连接器的文档清单接口在 V4.1.126 坏了（AGENTS.md K182），
    不能再依赖 `G.docs()` 查 uuid。
    """
    p = os.path.join(ROOT, '.work_route_20261205/board_docs.json')
    if os.path.exists(p):
        e = (json.load(open(p, encoding='utf-8')) or {}).get(board)
        if e and e.get('pcb'):
            return e['proj'], e['pcb']
    if '_b' in board:
        g, no = board.rsplit('_b', 1)
        return G.proj_of(g), G.docs(g)[int(no)]['pcb']
    p = os.path.join(ROOT, '.work_route_20261205/q4_resume.json')
    d = json.load(open(p, encoding='utf-8'))
    e = (d.get('signal_rework') or {}).get(board)
    if not e:
        raise RuntimeError('未知板名 %s（board_docs / q4_resume 里都没有）' % board)
    return e['proj'], e['pcb']


def open_doc_api(pcb, win):
    """按 uuid 直接开文档（官方 API）。

    CLI 的 `doc switch/open` 依赖坏掉的清单接口，会报
    `no document named or with uuid`；`eda.dmt_EditorControl.openDocument`
    仍可用，开成功后 `--doc <uuid>` 的读写都正常。
    """
    code = ("const t = await eda.dmt_EditorControl.openDocument('%s');"
            ' return String(t);' % pcb)
    rc, so = call(['debug', 'exec', '--window', win, '--timeout', '120',
                   '--code', code], 600)
    d = jl(so) or {}
    return ((d.get('context') or {}).get('documentUuid') == pcb)


def snapshot(base):
    """用 list --include-pads + track-list + via-list --fast 组出等价的 dump。

    2026-12-08 实测：`pcb dump --include-copper` 在对象多的板上（B05A_b4，1466 条线）
    会返回 `copper.lines=[] / vias=[]`，而 track-list / via-list --fast 同一时刻都正常。
    空铜模型会让后续打孔全部压在别的网走线上（一次 11 处 Clearance），
    所以这里直接绕开 dump，走三个独立的列表接口。
    """
    comps = []
    rc, so = call(['pcb', 'list', '--include-pads', '--include-bbox'] + base, 1800)
    d = jl(so) or {}
    comps = (d.get('result') or {}).get('components') or []
    lines = []
    rc, so2 = call(['pcb', 'track-list'] + base, 1800)
    d2 = jl(so2) or {}
    lines = (d2.get('result') or {}).get('lines') or []
    vias = []
    rc, so3 = call(['pcb', 'via-list', '--fast'] + base, 1200)
    d3 = jl(so3) or {}
    vias = (d3.get('result') or {}).get('vias') or []
    rc, so4 = call(['pcb', 'outline-get'] + base, 600)
    ol = (jl(so4) or {}).get('result') or {}
    poured = []
    try:
        rc, so5 = call(['pcb', 'poured-list'] + base, 1800)
        d5 = jl(so5) or {}
        poured = ((d5.get('result') or d5).get('poured')) or []
    except Exception:
        poured = []
    return {'components': comps, 'copper': {'lines': lines, 'vias': vias},
            'outline': ol, 'poured': poured}


def ready(base, pcb, proj, win, tries=3):
    """确认「工程已开 + 目标 PCB 成为前台文档 + 器件可读」。

    2026-12-08：`project open` 返回 false 但工程其实已打开是常态；
    真正的判据是 `pcb list` 能读出器件（读不到说明文档没就绪，
    此时 dump 的铜会是空表，后续打孔会压到别的网走线上）。
    """
    for i in range(tries):
        # 先用官方 API 按 uuid 开（CLI 的 doc switch 在 V4.1.126 已失效，K182）
        if not open_doc_api(pcb, win):
            call(['doc', 'switch', pcb, '--project', proj, '--window', win], 600)
        time.sleep(2)
        rc, so = call(['pcb', 'list'] + base, 900)
        d = jl(so) or {}
        comps = (d.get('result') or {}).get('components') or []
        if len(comps) > 0:
            return len(comps)
        time.sleep(5)
    return 0

def one(board, dry=False, rounds=2):
    proj, pcb = resolve(board)
    d = os.path.join(OUT, board)
    os.makedirs(d, exist_ok=True)
    win = window()
    if not win:
        raise RuntimeError('无窗口')
    base = ['--doc', pcb, '--project', proj, '--window', win]

    call(['project', 'open', '--project-uuid', proj, '--allow-discard-unsaved',
          '--skip-version-check', '--window', win], 900)
    n = ready(base, pcb, proj, win)
    if not n:
        raise RuntimeError('文档未就绪（pcb list 读不到器件）')
    log('%s 就绪（%d 个器件）' % (board, n))

    # 1) 放宽最小过孔外径（每块板都要写！）
    # 2026-12-08 教训：原先用 `--dry-run` 的 `changes` 判断“需不需要写”，
    # 但返回里没有这个键 ⇒ 判断永远为假、**一次也没写过**。
    # b1 之所以没问题，是之前手工改过；B06A_CONV2_b1 就报
    # `Physical Error: outer 15.8 should be 19.7~393.7`。
    global VIA_D, VIA_H
    if not dry:
        VIA_D, VIA_H = ensure_via_rule(base, board)
    rec = {'board': board, 'rounds': []}
    if not dry:
        ensure_pours(base, board)
    for rnd in range(rounds):
        raw, dd = None, None
        for att in range(3):
            raw = snapshot(base)
            set_bounds(raw)
            dd = E.build(raw)
            if len(dd['tracks']) > 0 or len(raw.get('components') or []) < 3:
                break
            log('%s !! 读到的铜为空（第 %d 次），重试' % (board, att + 1))
            time.sleep(6)
            focus()
        if not raw or not dd or len(dd['tracks']) == 0:
            rec['error'] = '读不到铜（重试 3 次）'
            break
        global FILLS
        try:
            FILLS = fills.load(json.dumps({'result': {'poured': raw.get('poured') or []}}))
        except Exception as e:
            log('%s !! 铺铜数据解析失败（%s），本轮不校验铺铜覆盖' % (board, e))
            FILLS = []
        if not FILLS:
            log('%s !! 没有材料化铺铜（poured 空），本轮只按几何规划' % board)
        else:
            build_main()
        dc = os.path.join(d, 'dump_%d.json' % rnd)
        json.dump(raw, open(dc, 'w', encoding='utf-8'), ensure_ascii=False)

        drc = drc_run(base)
        json.dump(drc or {}, open(os.path.join(d, 'drc_before_%d.json' % rnd), 'w',
                                  encoding='utf-8'), ensure_ascii=False)
        if not drc:
            rec['error'] = '起始 DRC 无效（不能当「已连通」）'
            log('%s r%d !! 起始 DRC 无效，停止' % (board, rnd))
            break
        cn = conn_nets(drc)
        pads = power_pads(drc, raw)
        log('%s r%d 未连 %s / 电源脚 %d' % (board, rnd,
                                          {k: v for k, v in cn.items() if k in POWER}, len(pads)))
        if not pads:
            rec['rounds'].append({'pads': 0, 'conn': cn})
            break
        # 每轮写入的孔/线不能太多：一次下发 20 个 via 会让连接器在十几次写入后
        # 进入 "connector did not respond"（K79 的成因），实测 B04R-9 就这么卡的。
        cap = int(os.environ.get('POWER_MAX_PER_ROUND') or 10)
        if cap and len(pads) > cap:
            log('%s r%d 本轮只处理 %d/%d 个脚（分轮写，避免宿主写死）'
                % (board, rnd, cap, len(pads)))
            pads = pads[:cap]

        plans = {n: {'net': n, 'lines': [], 'vias': []} for n in POWER}
        stat = {'inpad': 0, 'escape': 0, 'link': 0, 'padlink': 0, 'path': 0, 'fail': []}
        global PEERS, UNCONN
        PEERS, UNCONN = all_power_pads(raw), {p['suf'] for p in pads}
        for p in pads:
            lines, vias, how = plan_pad(dd, p)
            if how == 'fail':
                stat['fail'].append(p['suf'])
                continue
            stat[how] += 1
            plans[p['net']]['lines'].extend(lines)
            plans[p['net']]['vias'].extend(vias)
            add_to_model(dd, p['net'], lines, vias)
        log('%s r%d 方案 内孔%d 逃逸%d 直连%d 失败%d %s'
            % (board, rnd, stat['inpad'], stat['escape'], stat['link'],
               len(stat['fail']), stat['fail'][:6]))
        plist = [e for e in plans.values() if e['lines'] or e['vias']]
        if not plist:
            rec['rounds'].append({'pads': len(pads), 'wrote': 0, 'conn': cn,
                                  'fail': stat['fail']})
            break
        nl, nv = write_copper(base, plist, dry)
        log('%s r%d 写入 线%d 孔%d' % (board, rnd, nl, nv))
        if dry:
            rec['rounds'].append({'pads': len(pads), 'lines': nl, 'vias': nv, 'dry': True,
                                  'fail': stat['fail']})
            break
        call(['pcb', 'pour-rebuild'] + base, 2400)
        if not save_ok(base):
            rec['error'] = 'save 失败（铜可能没落盘）'
            log('%s r%d !! save 失败，停止本轮' % (board, rnd))
            break
        call(['doc', 'reload'] + base, 900)
        drc2 = drc_run(base)
        if not drc2:
            rec['error'] = '复验 DRC 无效（不是 0！）'
            log('%s r%d !! 复验 DRC 无效，不能当成功' % (board, rnd))
            break
        cn2 = conn_nets(drc2)
        c2 = (drc2 or {}).get('counts') or {}
        json.dump(drc2 or {}, open(os.path.join(d, 'drc_after_%d.json' % rnd), 'w',
                                   encoding='utf-8'), ensure_ascii=False)
        left_pads = power_pads(drc2, raw)
        lp = {n: 0 for n in POWER}
        for p_ in left_pads:
            lp[p_['net']] = lp.get(p_['net'], 0) + 1
        log('%s r%d 复验 %s 电源未连 %s（其中**焊盘** %s）'
            % (board, rnd, c2, {k: v for k, v in cn2.items() if k in POWER}, lp))
        rec['rounds'].append({'pads': len(pads), 'lines': nl, 'vias': nv,
                              'conn': cn2, 'counts': c2, 'fail': stat['fail'],
                              'left_pads': lp})
        if sum(v for k, v in cn2.items() if k in POWER) == 0:
            break
    # 收尾：清孤立电源过孔（默认关闭）
    # 2026-12-08 实测：DRC 的 "X is disconnected from other objects of the same network"
    # 是**逐个对象**报的，不代表该孔本身没用 —— b1 删了 13 个后 +5V 反而 8→10。
    if not dry and rec['rounds'] and os.environ.get('POWER_KILL_ORPHANS') == '1':
        last = json.load(open(os.path.join(d, 'drc_after_%d.json' % (len(rec['rounds']) - 1)),
                              encoding='utf-8'))
        k = kill_orphan_vias(base, last, board)
        if k:
            drc3 = drc_run(base)
            cn3 = conn_nets(drc3)
            json.dump(drc3 or {}, open(os.path.join(d, 'drc_final.json'), 'w',
                                       encoding='utf-8'), ensure_ascii=False)
            rec['orphans'] = k
            rec['final'] = {'conn': cn3, 'counts': (drc3 or {}).get('counts') or {}}
            log('%s 最终 %s 电源未连 %s' % (board, rec['final']['counts'],
                                          {kk: vv for kk, vv in cn3.items() if kk in POWER}))
    json.dump(rec, open(os.path.join(d, 'rec.json'), 'w', encoding='utf-8'),
              ensure_ascii=False, indent=1)
    return rec


def main():
    a = sys.argv[1:]
    dry = '--dry' in a
    rounds = 2
    boards = []
    i = 0
    while i < len(a):
        if a[i] == '--rounds':
            rounds = int(a[i + 1])
            i += 2
            continue
        if not a[i].startswith('--'):
            boards.append(a[i])
        i += 1
    if not window():
        log('!! 无窗口')
        return 2
    recs = []
    with eda_lock(timeout=28800, tag='finish'):
        for b in boards:
            try:
                recs.append(one(b, dry, rounds))
            except Exception as e:
                log('%s FAIL %s' % (b, str(e)[:200]))
                recs.append({'board': b, 'error': str(e)[:200]})
    os.makedirs(OUT, exist_ok=True)
    p = os.path.join(OUT, '_summary_%s.json' % time.strftime('%H%M%S'))
    json.dump(recs, open(p, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log('汇总 -> %s' % p)
    for r in recs:
        log('  %s' % json.dumps(r, ensure_ascii=False)[:240])
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
