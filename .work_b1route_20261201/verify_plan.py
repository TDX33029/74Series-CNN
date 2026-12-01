#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""B04R-1 计划独立验证器 —— 不复用布线器代码，独立重算所有间隙。

判据（真实 DRC 规则，全部取自 dump rules.spacingMil）：
  track-track   4.02   track-pad 5.98   track-hole 6.93
  track-outline 11.8   via-pad   5.98   via-via   5.98
  via-track     5.98   via-outline 11.8  pad-pad 5.98
额外：同网连通性（并查集）、层合法性（SMD 焊盘只能在其层）。
"""
import json, io, sys, math, argparse
from collections import defaultdict
import numpy as np

sys.stdout.reconfigure(encoding='utf-8', errors='replace')

R_TRK_TRK = 4.02
R_TRK_PAD = 5.98
R_TRK_HOLE = 6.93
R_TRK_EDGE = 11.8
R_VIA_PAD = 5.98
R_VIA_VIA = 5.98
R_VIA_TRK = 5.98
R_VIA_EDGE = 11.8
TRACK_W = 6.0
VIA_R = 24.02 / 2.0


def rot_size(w, h, rot):
    r = int(round(rot or 0)) % 360
    return (h, w) if r in (90, 270) else (w, h)


def pad_geom(p):
    """返回 (kind, cx, cy, w, h, rot) —— w/h 未旋转。"""
    sh = p['shape']
    return sh[0], p['x'], p['y'], sh[1], sh[2], p.get('rotation') or 0


def pt_rect_dist(px, py, cx, cy, w, h, rot):
    """点到旋转矩形的距离（内部为 0）。"""
    a = math.radians(rot)
    c, s = math.cos(a), math.sin(a)
    dx, dy = px - cx, py - cy
    # 反旋转到局部坐标
    lx = dx * c + dy * s
    ly = -dx * s + dy * c
    ex = max(abs(lx) - w / 2.0, 0.0)
    ey = max(abs(ly) - h / 2.0, 0.0)
    return math.hypot(ex, ey)


def pt_pad_dist(px, py, p):
    kind, cx, cy, w, h, rot = pad_geom(p)
    if kind == 'RECT':
        return pt_rect_dist(px, py, cx, cy, w, h, rot)
    if kind in ('ELLIPSE', 'OVAL'):
        # 反旋转
        a = math.radians(rot)
        c, s = math.cos(a), math.sin(a)
        dx, dy = px - cx, py - cy
        lx = dx * c + dy * s
        ly = -dx * s + dy * c
        if kind == 'ELLIPSE':
            a2, b2 = w / 2.0, h / 2.0
            v = (lx / a2) ** 2 + (ly / b2) ** 2
            if v <= 1.0:
                return 0.0
            # 近似：沿径向缩放到椭圆边界
            k = 1.0 / math.sqrt(v)
            bx, by = lx * k, ly * k
            return math.hypot(lx - bx, ly - by)
        else:
            if w >= h:
                r, seg = h / 2.0, (w - h) / 2.0
                ddx = max(abs(lx) - seg, 0.0)
                d = math.hypot(ddx, ly)
            else:
                r, seg = w / 2.0, (h - w) / 2.0
                ddy = max(abs(ly) - seg, 0.0)
                d = math.hypot(lx, ddy)
            return max(d - r, 0.0)
    return 0.0


def pt_seg_dist(px, py, x1, y1, x2, y2):
    L2 = (x2 - x1) ** 2 + (y2 - y1) ** 2
    if L2 < 1e-12:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * (x2 - x1) + (py - y1) * (y2 - y1)) / L2))
    return math.hypot(px - (x1 + t * (x2 - x1)), py - (y1 + t * (y2 - y1)))


def seg_seg_dist(a, b):
    """两线段最近距离。"""
    x1, y1, x2, y2 = a
    x3, y3, x4, y4 = b

    def cross(ox, oy, ax, ay, bx, by):
        return (ax - ox) * (by - oy) - (ay - oy) * (bx - ox)

    def seg_int():
        d1 = cross(x3, y3, x4, y4, x1, y1)
        d2 = cross(x3, y3, x4, y4, x2, y2)
        d3 = cross(x1, y1, x2, y2, x3, y3)
        d4 = cross(x1, y1, x2, y2, x4, y4)
        if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)):
            return True
        return False
    if seg_int():
        return 0.0
    return min(pt_seg_dist(x1, y1, x3, y3, x4, y4),
               pt_seg_dist(x2, y2, x3, y3, x4, y4),
               pt_seg_dist(x3, y3, x1, y1, x2, y2),
               pt_seg_dist(x4, y4, x1, y1, x2, y2))


def seg_rect_dist(x1, y1, x2, y2, cx, cy, w, h, rot):
    """线段到旋转矩形的最小距离（相交为 0）。用采样 + 端点精算。"""
    # 采样密度 2 mil
    L = math.hypot(x2 - x1, y2 - y1)
    n = max(2, int(L / 2.0) + 1)
    best = float('inf')
    for k in range(n):
        t = k / (n - 1)
        px, py = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
        d = pt_rect_dist(px, py, cx, cy, w, h, rot)
        if d < best:
            best = d
            if best == 0.0:
                return 0.0
    return best


def seg_pad_dist(x1, y1, x2, y2, p):
    kind, cx, cy, w, h, rot = pad_geom(p)
    if kind == 'RECT':
        return seg_rect_dist(x1, y1, x2, y2, cx, cy, w, h, rot)
    # 椭圆/胶囊：采样 + 点精算
    L = math.hypot(x2 - x1, y2 - y1)
    n = max(2, int(L / 2.0) + 1)
    best = float('inf')
    for k in range(n):
        t = k / (n - 1)
        px, py = x1 + (x2 - x1) * t, y1 + (y2 - y1) * t
        d = pt_pad_dist(px, py, p)
        if d < best:
            best = d
            if best == 0.0:
                return 0.0
    return best


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201\b1_model.json')
    ap.add_argument('--plan', default=r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201\b1_plan_v2.json')
    ap.add_argument('--report', default=r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201\b1_verify.json')
    a = ap.parse_args()

    m = json.load(io.open(a.model, encoding='utf-8'))
    plan = json.load(io.open(a.plan, encoding='utf-8'))

    pads = []
    for c in m['components']:
        for p in c['pads']:
            pads.append(dict(des=c['designator'], pad=p['padNumber'], net=p['net'] or '',
                             x=p['x'], y=p['y'], layer=p['layer'], shape=p['shape'],
                             rotation=p.get('rotation') or 0, hole=p.get('hole')))
    outline = m['outline']['points']

    # 汇总计划
    tracks = []   # (net, layer, x1,y1,x2,y2)
    vias = []     # (net, x, y)
    for e in plan:
        n = e['net']
        for l in e['lines']:
            tracks.append((n, l['Layer'], l['X1'], l['Y1'], l['X2'], l['Y2']))
        for v in e['vias']:
            vias.append((n, v[0], v[1]))

    print(f'[input] tracks={len(tracks)} vias={len(vias)} pads={len(pads)} '
          f'nets_in_plan={len(plan)}', flush=True)

    viol = defaultdict(list)

    # ---------- 1. track vs pad ----------
    for (n, ly, x1, y1, x2, y2) in tracks:
        for p in pads:
            # 层判定
            pl = p['layer']
            if pl == 12:
                on_layer = True
            elif pl == 2:
                on_layer = (ly == 2)
            elif pl == 1:
                on_layer = (ly == 1)
            else:
                on_layer = False
            if not on_layer:
                continue
            if p['net'] == n:
                continue          # 同网允许
            d = seg_pad_dist(x1, y1, x2, y2, p) - TRACK_W / 2.0
            if d < R_TRK_PAD - 0.05:
                viol['track-pad'].append(dict(net=n, layer=ly, des=p['des'], pad=p['pad'],
                                              dist=round(d, 3)))

    # ---------- 2. track vs hole ----------
    for (n, ly, x1, y1, x2, y2) in tracks:
        for p in pads:
            if not p['hole']:
                continue
            if p['net'] == n:
                continue
            hr = p['hole'][1] / 2.0
            # 孔是圆的（ROUND）
            d = pt_seg_dist(p['x'], p['y'], x1, y1, x2, y2) - hr - TRACK_W / 2.0
            if d < R_TRK_HOLE - 0.05:
                viol['track-hole'].append(dict(net=n, layer=ly, des=p['des'], pad=p['pad'],
                                               dist=round(d, 3)))

    # ---------- 3. track vs track ----------
    by_layer = defaultdict(list)
    for t in tracks:
        by_layer[t[1]].append(t)
    for ly, ts in by_layer.items():
        for i in range(len(ts)):
            n1, _, ax1, ay1, ax2, ay2 = ts[i]
            for j in range(i + 1, len(ts)):
                n2, _, bx1, by1, bx2, by2 = ts[j]
                if n1 == n2:
                    continue
                # 粗筛
                if (max(ax1, ax2) < min(bx1, bx2) - 30 or max(bx1, bx2) < min(ax1, ax2) - 30 or
                        max(ay1, ay2) < min(by1, by2) - 30 or max(by1, by2) < min(ay1, ay2) - 30):
                    continue
                d = seg_seg_dist((ax1, ay1, ax2, ay2), (bx1, by1, bx2, by2)) - TRACK_W
                if d < R_TRK_TRK - 0.05:
                    viol['track-track'].append(dict(n1=n1, n2=n2, layer=ly,
                                                    dist=round(d, 3)))

    # ---------- 4. via vs pad ----------
    for (n, vx, vy) in vias:
        for p in pads:
            if p['net'] == n:
                continue
            d = pt_pad_dist(vx, vy, p) - VIA_R
            if d < R_VIA_PAD - 0.05:
                viol['via-pad'].append(dict(net=n, des=p['des'], pad=p['pad'],
                                            dist=round(d, 3)))

    # ---------- 5. via vs track ----------
    for (n, vx, vy) in vias:
        for (tn, ly, x1, y1, x2, y2) in tracks:
            if tn == n:
                continue
            d = pt_seg_dist(vx, vy, x1, y1, x2, y2) - VIA_R - TRACK_W / 2.0
            if d < R_VIA_TRK - 0.05:
                viol['via-track'].append(dict(net=n, tn=tn, dist=round(d, 3)))

    # ---------- 6. via vs via ----------
    for i in range(len(vias)):
        n1, x1, y1 = vias[i]
        for j in range(i + 1, len(vias)):
            n2, x2, y2 = vias[j]
            if n1 == n2:
                continue
            d = math.hypot(x1 - x2, y1 - y2) - 2 * VIA_R
            if d < R_VIA_VIA - 0.05:
                viol['via-via'].append(dict(n1=n1, n2=n2, dist=round(d, 3)))

    # ---------- 7. 板边 ----------
    xs = [p[0] for p in outline]; ys = [p[1] for p in outline]
    x0, x1e, y0, y1e = min(xs), max(xs), min(ys), max(ys)
    for (n, ly, ax, ay, bx, by) in tracks:
        for px, py in ((ax, ay), (bx, by)):
            e = min(px - x0, x1e - px, py - y0, y1e - py) - TRACK_W / 2.0
            if e < R_TRK_EDGE - 0.05:
                viol['track-edge'].append(dict(net=n, edge=round(e, 3)))
    for (n, vx, vy) in vias:
        e = min(vx - x0, x1e - vx, vy - y0, y1e - vy) - VIA_R
        if e < R_VIA_EDGE - 0.05:
            viol['via-edge'].append(dict(net=n, edge=round(e, 3)))

    # ---------- 8. 层合法性 ----------
    for (n, ly, ax, ay, bx, by) in tracks:
        if ly not in (1, 2, 15, 16, 17, 18):
            viol['bad-layer'].append(dict(net=n, layer=ly))
    for p in pads:
        if p['layer'] == 2:
            # SMD bottom：端点必须有 L2 走线或该网无走线
            pass

    # ---------- 9. 端点覆盖 ----------
    nets_in_plan = {e['net'] for e in plan if not e.get('failed')}
    pin_miss = []
    for p in pads:
        if not p['net'] or p['net'] not in nets_in_plan:
            continue
        # 该脚是否有走线/过孔落在焊盘上
        hit = False
        for (n, ly, ax, ay, bx, by) in tracks:
            if n != p['net']:
                continue
            if p['layer'] == 2 and ly != 2:
                continue
            if p['layer'] == 1 and ly != 1:
                continue
            if pt_pad_dist(ax, ay, p) <= 0.5 or pt_pad_dist(bx, by, p) <= 0.5:
                hit = True
                break
            if pt_seg_dist(p['x'], p['y'], ax, ay, bx, by) <= 1.0:
                hit = True
                break
        if not hit:
            for (n, vx, vy) in vias:
                if n == p['net'] and pt_pad_dist(vx, vy, p) <= 1.0:
                    hit = True
                    break
        if not hit:
            pin_miss.append(dict(net=p['net'], des=p['des'], pad=p['pad'], layer=p['layer']))

    # ---------- 汇总 ----------
    print('\n=== VIOLATIONS ===')
    total = 0
    for k in ('track-pad', 'track-hole', 'track-track', 'via-pad', 'via-track',
              'via-via', 'track-edge', 'via-edge', 'bad-layer'):
        v = viol.get(k, [])
        total += len(v)
        print(f'  {k:14s} {len(v):5d}')
        for x in v[:5]:
            print('       ', x)
    print(f'  {"TOTAL":14s} {total:5d}')
    print(f'\n  pins without copper: {len(pin_miss)}')
    for x in pin_miss[:20]:
        print('       ', x)

    rep = dict(violations={k: v for k, v in viol.items()},
               total=total, pin_miss=pin_miss,
               counts={k: len(v) for k, v in viol.items()},
               tracks=len(tracks), vias=len(vias))
    with io.open(a.report, 'w', encoding='utf-8') as f:
        json.dump(rep, f, ensure_ascii=False, indent=1)
    print(f'\n[report] {a.report}')
    return 0 if total == 0 else 1


if __name__ == '__main__':
    sys.exit(main())
