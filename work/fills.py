# -*- coding: utf-8 -*-
"""解析 `pcb poured-list`：拿到**材料化**的铺铜铜岛，判断任意点是否落在铜里。

这是判断「逃逸线终点到底有没有铜」的唯一可靠依据 —— dump 只给铺铜**边界**，
不给填出来的铜。2026-12-08 用它定位 +5V / GND / +VLED 的真实铜区。

数据格式（实测）：
  result.poured[i] = {net, layer, fills:[{fill:true, source:[subpath, ...]}]}
  subpath 是 token 流： [x, y, "ARC", sweepDeg, x, y, "L", x, y, ...]
  ⇒ ARC 的语义是「从当前点到 (x,y)、扫过 sweepDeg 度」，必须按真圆弧采样，
    用弦近似会把 180° 半圆削掉一个半径（45 mil 级别），后面判断全错。
"""
import json
import math


def _arc_points(x0, y0, sweep, x1, y1, step=6.0):
    """返回从 (x0,y0) 到 (x1,y1) 的圆弧中间点（不含两端）。"""
    c = math.hypot(x1 - x0, y1 - y0)
    if c < 1e-9 or abs(sweep) < 1e-9:
        return []
    th = math.radians(sweep)
    s = math.sin(abs(th) / 2.0)
    if s < 1e-6:
        r = c / 2.0
    else:
        r = (c / 2.0) / s
    mx, my = (x0 + x1) / 2.0, (y0 + y1) / 2.0
    h2 = r * r - (c / 2.0) ** 2
    h = math.sqrt(h2) if h2 > 0 else 0.0
    ux, uy = (x1 - x0) / c, (y1 - y0) / c
    cands = [(mx - uy * h, my + ux * h), (mx + uy * h, my - ux * h)]
    best = None
    for (cx, cy) in cands:
        a0 = math.atan2(y0 - cy, x0 - cx)
        a1 = math.atan2(y1 - cy, x1 - cx)
        da = a1 - a0
        while da > math.pi:
            da -= 2 * math.pi
        while da < -math.pi:
            da += 2 * math.pi
        err = abs(da - th)
        if best is None or err < best[0]:
            best = (err, cx, cy, a0, da)
    _e, cx, cy, a0, da = best
    n = max(2, int(abs(math.degrees(da)) / step) + 1)
    pts = []
    for i in range(1, n):
        a = a0 + da * i / float(n)
        pts.append((cx + r * math.cos(a), cy + r * math.sin(a)))
    return pts


def _ring(sub):
    pts = []
    i = 0
    cur = None
    while i < len(sub):
        t = sub[i]
        if t == 'L':
            i += 1
            continue
        if t == 'ARC':
            i += 1
            if i + 2 < len(sub):
                try:
                    sweep = float(sub[i])
                    ex, ey = float(sub[i + 1]), float(sub[i + 2])
                except Exception:
                    break
                if cur is not None:
                    pts.extend(_arc_points(cur[0], cur[1], sweep, ex, ey))
                pts.append((ex, ey))
                cur = (ex, ey)
                i += 3
            else:
                break
            continue
        if isinstance(t, (int, float)) and i + 1 < len(sub) and \
                isinstance(sub[i + 1], (int, float)):
            cur = (float(t), float(sub[i + 1]))
            pts.append(cur)
            i += 2
            continue
        i += 1
    return pts


def _bbox(ring):
    xs = [p[0] for p in ring]
    ys = [p[1] for p in ring]
    return (min(xs), min(ys), max(xs), max(ys))


def load(path_or_text):
    """→ [(net, layer, [ring,...], bbox)]"""
    t = path_or_text
    if len(t) < 4096 and t[-5:].lower() == '.json':
        t = open(t, encoding='utf-8').read()
    i = min(k for k in (t.find('{'), t.find('[')) if k >= 0)
    d = json.JSONDecoder().raw_decode(t[i:])[0]
    r = d.get('result') or d
    out = []
    for row in r.get('poured') or []:
        net = row.get('net') or ''
        lay = int(row.get('layer') or 0)
        for f in row.get('fills') or []:
            if not f.get('fill', True):
                continue
            rings = []
            for sub in f.get('source') or []:
                if isinstance(sub, list):
                    rg = _ring(sub)
                    if len(rg) >= 3:
                        rings.append(rg)
            if rings:
                out.append((net, lay, rings, _bbox(rings[0])))
    return out


def _in_ring(ring, x, y):
    n = len(ring)
    inside = False
    j = n - 1
    for i in range(n):
        x1, y1 = ring[i]
        x2, y2 = ring[j]
        if (y1 > y) != (y2 > y):
            xa = x1 + (y - y1) * (x2 - x1) / (y2 - y1)
            if x < xa:
                inside = not inside
        j = i
    return inside


def inside(fl, net, lay, x, y):
    """该点是否落在 (net, lay) 的实体铜里（孔按奇偶规则自动排除）。"""
    for (n, L, rings, bb) in fl:
        if n != net or L != lay:
            continue
        if not (bb[0] - 1 <= x <= bb[2] + 1 and bb[1] - 1 <= y <= bb[3] + 1):
            continue
        hit = False
        for ring in rings:
            if _in_ring(ring, x, y):
                hit = not hit
        if hit:
            return True
    return False


def bbox_of(fl, net, lay):
    bb = None
    for (n, L, rings, b) in fl:
        if n != net or L != lay:
            continue
        bb = b if bb is None else (min(bb[0], b[0]), min(bb[1], b[1]),
                                   max(bb[2], b[2]), max(bb[3], b[3]))
    return bb


def nfills(fl, net, lay):
    return sum(1 for (n, L, _r, _b) in fl if n == net and L == lay)
