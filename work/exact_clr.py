# -*- coding: utf-8 -*-
"""精确间距判定（替代「bbox 相交」的保守估计）。

2026-12-08 实测：`power_vias._stitch_violations` 把每条走线当成**轴对齐包围盒**，
45° 斜线的 bbox 是一个 226×226 的方块，于是焊盘旁边的斜线会把整个方块判成禁区。
b1 的 26 个 GND 脚「打不了孔」里绝大多数是这种**假阳性**：
实际离斜线中心还有 20~40 mil。

本模块按真实几何算：点/线段/矩形距离，规则用实测值
  track↔track 4.02 / 焊盘↔track 5.98 / via↔track 5.98 / via↔via 5.98 / via↔pad 5.98
"""
import math

CLR_TRK = 4.02
CLR_PAD = 5.98
CLR_VIA = 5.98
CLR_HOLE = 11.8          # 钻孔↔钻孔（0.3 mm），**与网络无关**，同网也管
EDGE = 12.0
W, H = 3937.008, 3228.3465


def _ln(ln):
    if 'x1' in ln:
        return (float(ln['x1']), float(ln['y1']), float(ln['x2']), float(ln['y2']))
    return (float(ln['startX']), float(ln['startY']),
            float(ln['endX']), float(ln['endY']))


def build(dump):
    d = {'tracks': [], 'pads': [], 'vias': [], 'holes': [], 'box': []}
    ob = dump.get('outline') or {}
    pts = ob.get('points') or ob.get('vertices') or []
    if pts:
        xs = [float(p[0]) for p in pts]
        ys = [float(p[1]) for p in pts]
        d['box'] = (min(xs), min(ys), max(xs), max(ys))
    co = dump.get('copper') or {}
    for ln in co.get('lines') or []:
        try:
            x1, y1, x2, y2 = _ln(ln)
        except Exception:
            continue
        d['tracks'].append((ln.get('net') or '', int(ln.get('layer') or 1),
                            x1, y1, x2, y2, float(ln.get('width') or 6)))
    for c in dump.get('components') or []:
        for p in c.get('pads') or []:
            try:
                x, y = float(p['x']), float(p['y'])
            except Exception:
                continue
            w = float(p.get('width') or 10)
            h = float(p.get('height') or 10)
            lay = int(p.get('layer') or 0)
            sh = p.get('shape') or []
            kind = 'rect'
            if sh and isinstance(sh[0], str):
                t0 = sh[0].upper()
                if t0.startswith('ELLIPSE') or t0.startswith('CIRCLE'):
                    kind = 'ellipse'
                elif t0.startswith('OVAL'):
                    kind = 'oval'
            d['pads'].append((p.get('net') or '', 0 if lay == 12 else lay,
                              x, y, w, h, kind))
            ho = p.get('hole') or []
            if lay == 12 and len(ho) >= 2 and isinstance(ho[1], (int, float)):
                d['holes'].append((p.get('net') or '', x, y, float(ho[1])))
    for v in co.get('vias') or []:
        try:
            d['vias'].append((v.get('net') or '', float(v['x']), float(v['y']),
                              float(v.get('diameter') or 24)))
            d['holes'].append((v.get('net') or '', float(v['x']), float(v['y']),
                               float(v.get('holeDiameter') or 12)))
        except Exception:
            pass
    return d


def seg_pt(x1, y1, x2, y2, px, py):
    dx, dy = x2 - x1, y2 - y1
    L2 = dx * dx + dy * dy
    if L2 <= 1e-12:
        return math.hypot(px - x1, py - y1)
    t = max(0.0, min(1.0, ((px - x1) * dx + (py - y1) * dy) / L2))
    return math.hypot(px - (x1 + t * dx), py - (y1 + t * dy))


def seg_seg(a, b):
    """两线段最短距离（含端点）。"""
    ax1, ay1, ax2, ay2 = a
    bx1, by1, bx2, by2 = b

    def cross(c, d):
        return c[0] * d[1] - c[1] * d[0]

    def ccw(p1, p2, p3):
        return cross((p3[0] - p1[0], p3[1] - p1[1]), (p2[0] - p1[0], p2[1] - p1[1]))

    d1 = ccw((ax1, ay1), (ax2, ay2), (bx1, by1))
    d2 = ccw((ax1, ay1), (ax2, ay2), (bx2, by2))
    d3 = ccw((bx1, by1), (bx2, by2), (ax1, ay1))
    d4 = ccw((bx1, by1), (bx2, by2), (ax2, ay2))
    if ((d1 > 0) != (d2 > 0)) and ((d3 > 0) != (d4 > 0)) and d1 and d2 and d3 and d4:
        return 0.0
    return min(seg_pt(ax1, ay1, ax2, ay2, bx1, by1), seg_pt(ax1, ay1, ax2, ay2, bx2, by2),
               seg_pt(bx1, by1, bx2, by2, ax1, ay1), seg_pt(bx1, by1, bx2, by2, ax2, ay2))


def box_pt(x0, y0, x1, y1, px, py):
    dx = max(x0 - px, 0.0, px - x1)
    dy = max(y0 - py, 0.0, py - y1)
    return math.hypot(dx, dy)


def seg_box(a, x0, y0, x1, y1):
    """线段到矩形的最短距离。"""
    ax1, ay1, ax2, ay2 = a
    if x0 <= ax1 <= x1 and y0 <= ay1 <= y1:
        return 0.0
    if x0 <= ax2 <= x1 and y0 <= ay2 <= y1:
        return 0.0
    edges = [(x0, y0, x1, y0), (x1, y0, x1, y1), (x1, y1, x0, y1), (x0, y1, x0, y0)]
    m = min(seg_pt(*e, ax1, ay1) for e in edges)
    m = min(m, min(seg_pt(*e, ax2, ay2) for e in edges))
    # 线段穿过矩形（端点都在外、但有边相交）
    m = min(m, min(seg_seg(a, e) for e in edges))
    return m



# ---------------------------------------------------------------- 形状感知
def pad_dist(p, x, y):
    """点到焊盘**真实铜**的距离（0 = 落在铜里）。rect / ellipse / oval。"""
    _n, _lay, px, py, w, h, kind = p
    dx, dy = x - px, y - py
    if kind == 'rect':
        return box_pt(px - w / 2.0, py - h / 2.0, px + w / 2.0, py + h / 2.0, x, y)
    a, b = w / 2.0, h / 2.0
    if kind == 'ellipse':
        if a <= 0 or b <= 0:
            return math.hypot(dx, dy)
        den = math.hypot(dx / a, dy / b)
        if den <= 1.0:
            return 0.0
        L = math.hypot(dx, dy)
        return L - L / den
    if kind == 'oval':
        if a >= b:      # 横向跑道
            half = a - b
            d = seg_pt(px - half, py, px + half, py, x, y)
            return max(0.0, d - b)
        half = b - a
        d = seg_pt(px, py - half, px, py + half, x, y)
        return max(0.0, d - a)
    return box_pt(px - a, py - b, px + a, py + b, x, y)


def seg_pad_dist(p, x1, y1, x2, y2, w=6.0):
    """线段（中心线）到焊盘铜的距离，已扣掉线宽一半。"""
    _n, _lay, px, py, pw, ph, kind = p
    if kind == 'rect':
        return seg_box((x1, y1, x2, y2), px - pw / 2.0, py - ph / 2.0,
                       px + pw / 2.0, py + ph / 2.0) - w / 2.0
    best = min(pad_dist(p, x1, y1), pad_dist(p, x2, y2))
    L = math.hypot(x2 - x1, y2 - y1)
    n = max(2, int(L / 2.0) + 1)
    for i in range(1, n):
        t = i / float(n)
        best = min(best, pad_dist(p, x1 + (x2 - x1) * t, y1 + (y2 - y1) * t))
    return best - w / 2.0

def room(d, net, lay, x, y):
    """该点在本层「离最近异网铜」的距离 —— 越大越像铺铜主体内部（不是被裁的窄缝）。"""
    m = 1e9
    for (n, l2, x1, y1, x2, y2, w) in d['tracks']:
        if n == net or l2 != lay:
            continue
        m = min(m, seg_pt(x1, y1, x2, y2, x, y) - w / 2.0)
    for p in d['pads']:
        if p[0] == net or p[1] not in (0, lay):
            continue
        m = min(m, pad_dist(p, x, y))
    for (n, vx, vy, vd) in d['vias']:
        if n == net:
            continue
        m = min(m, math.hypot(vx - x, vy - y) - vd / 2.0)
    if d['box']:
        bx0, by0, bx1, by1 = d['box']
        m = min(m, x - bx0, y - by0, bx1 - x, by1 - y)
    return m


def via_bad(d, net, x, y, r=7.875, extra=0.0):
    """返回 (kind, net, dist) 列表；空 = 合法。"""
    bad = []
    for (n, lay, x1, y1, x2, y2, w) in d['tracks']:
        if n == net:
            continue
        dist = seg_pt(x1, y1, x2, y2, x, y) - w / 2.0
        if dist < r + CLR_VIA + extra:
            bad.append(('track', n, round(dist - r, 2), lay))
    for p in d['pads']:
        if p[0] == net:
            continue
        dist = pad_dist(p, x, y)
        if dist < r + CLR_PAD + extra:
            bad.append(('pad', p[0], round(dist - r, 2), p[1]))
    for (n, vx, vy, vd) in d['vias']:
        if n == net:
            continue
        dist = math.hypot(vx - x, vy - y) - vd / 2.0
        if dist < r + CLR_VIA + extra:
            bad.append(('via', n, round(dist - r, 2), 0))
    # 钻孔↔钻孔：与网络无关（同网也查），实测规则 11.8 mil（0.3 mm）
    for (n, hx, hy, hd) in d['holes']:
        dist = math.hypot(hx - x, hy - y) - (hd + 11.811) / 2.0
        if dist < CLR_HOLE + extra:
            bad.append(('hole', n, round(dist, 2), 0))
    if d['box']:
        bx0, by0, bx1, by1 = d['box']
        # 到板框**边线**的距离（点在框内时 box_pt 恒为 0，不能直接用）
        dist = min(x - bx0, y - by0, bx1 - x, by1 - y)
        if dist < r + EDGE + extra:
            bad.append(('edge', '', round(dist - r, 2), 0))
    return bad


def seg_bad(d, net, lay, x1, y1, x2, y2, w=6.0, extra=0.0):
    bad = []
    for (n, l2, ax1, ay1, ax2, ay2, aw) in d['tracks']:
        if n == net or l2 != lay:
            continue
        dist = seg_seg((x1, y1, x2, y2), (ax1, ay1, ax2, ay2)) - (w + aw) / 2.0
        if dist < CLR_TRK + extra:
            bad.append(('track', n, round(dist, 2), l2))
    for p in d['pads']:
        if p[0] == net or p[1] not in (0, lay):
            continue
        dist = seg_pad_dist(p, x1, y1, x2, y2, w)
        if dist < CLR_PAD + extra:
            bad.append(('pad', p[0], round(dist, 2), p[1]))
    for (n, vx, vy, vd) in d['vias']:
        if n == net:
            continue
        # 2026-12-08 修：原来少减了线宽一半，导致「线边到孔边」只有 3.8mil 也判合格
        # （b2 实测 6 处 Track↔Via 3.8~5.6mil，DRC 报错）
        dist = seg_pt(x1, y1, x2, y2, vx, vy) - vd / 2.0 - w / 2.0
        if dist < CLR_VIA + extra:
            bad.append(('via', n, round(dist, 2), 0))
    return bad


def _box_gap(a, b):
    dx = max(b[0] - a[2], a[0] - b[2], 0.0)
    dy = max(b[1] - a[3], a[1] - b[3], 0.0)
    return math.hypot(dx, dy)


def tightest(dump, k=8, window=60.0):
    """板上最紧的 k 处异网间距（含钻孔↔钻孔）。

    margin = 实际间距 − 规则要求，负数即违规。焊盘按**真实形状**算
    （DIP 是 ELLIPSE、DIP-20 是 OVAL，用外接矩形当铜会把斜线全判成压焊盘）。
    """
    d = build(dump)
    items = []
    for (n, lay, x1, y1, x2, y2, w) in d['tracks']:
        items.append((min(x1, x2) - w / 2, min(y1, y2) - w / 2,
                      max(x1, x2) + w / 2, max(y1, y2) + w / 2,
                      (lay,), n, 'track', (x1, y1, x2, y2, w)))
    for p in d['pads']:
        n, lay, px, py, w, h, _kind = p
        items.append((px - w / 2, py - h / 2, px + w / 2, py + h / 2,
                      None if lay == 0 else (lay,), n, 'pad', p))
    for (n, vx, vy, vd) in d['vias']:
        items.append((vx - vd / 2, vy - vd / 2, vx + vd / 2, vy + vd / 2,
                      None, n, 'via', (vx, vy, vd)))
    for (n, hx, hy, hd) in d['holes']:
        items.append((hx - hd / 2, hy - hd / 2, hx + hd / 2, hy + hd / 2,
                      None, n, 'hole', (hx, hy, hd)))
    items.sort(key=lambda t: t[0])
    out = []
    for i in range(len(items)):
        a = items[i]
        for j in range(i + 1, len(items)):
            b = items[j]
            if b[0] > a[2] + window:
                break
            if a[5] and b[5] and a[5] == b[5]:
                continue
            if a[4] and b[4] and not set(a[4]) & set(b[4]):
                continue
            if _box_gap(a, b) > window:
                continue
            ka, kb = a[6], b[6]
            if ka == 'hole' or kb == 'hole':
                if ka != 'hole' or kb != 'hole':
                    continue
                dist = math.hypot(a[7][0] - b[7][0], a[7][1] - b[7][1])                     - (a[7][2] + b[7][2]) / 2.0
                req = CLR_HOLE
                desc = '钻孔↔钻孔 %s/%s' % (a[5], b[5])
            elif ka == 'track' and kb == 'track':
                dist = seg_seg(a[7][:4], b[7][:4]) - (a[7][4] + b[7][4]) / 2.0
                req = CLR_TRK
                desc = '走线↔走线 %s/%s' % (a[5], b[5])
            elif ka == 'track' and kb == 'pad':
                dist = seg_pad_dist(b[7], a[7][0], a[7][1], a[7][2], a[7][3], a[7][4])
                req = CLR_PAD
                desc = '走线↔焊盘 %s/%s' % (a[5], b[5])
            elif ka == 'pad' and kb == 'track':
                dist = seg_pad_dist(a[7], b[7][0], b[7][1], b[7][2], b[7][3], b[7][4])
                req = CLR_PAD
                desc = '走线↔焊盘 %s/%s' % (b[5], a[5])
            elif ka == 'track' and kb == 'via':
                dist = seg_pt(a[7][0], a[7][1], a[7][2], a[7][3], b[7][0], b[7][1])                     - b[7][2] / 2.0 - a[7][4] / 2.0
                req = CLR_VIA
                desc = '走线↔过孔 %s/%s' % (a[5], b[5])
            elif ka == 'via' and kb == 'track':
                dist = seg_pt(b[7][0], b[7][1], b[7][2], b[7][3], a[7][0], a[7][1])                     - a[7][2] / 2.0 - b[7][4] / 2.0
                req = CLR_VIA
                desc = '走线↔过孔 %s/%s' % (b[5], a[5])
            elif ka == 'pad' and kb == 'pad':
                dist = _box_gap(a, b)
                req = CLR_PAD
                desc = '焊盘↔焊盘 %s/%s' % (a[5], b[5])
            elif ka == 'via' and kb == 'via':
                dist = math.hypot(a[7][0] - b[7][0], a[7][1] - b[7][1])                     - (a[7][2] + b[7][2]) / 2.0
                req = CLR_VIA
                desc = '过孔↔过孔 %s/%s' % (a[5], b[5])
            elif ka == 'via' and kb == 'pad':
                dist = pad_dist(b[7], a[7][0], a[7][1]) - a[7][2] / 2.0
                req = CLR_VIA
                desc = '过孔↔焊盘 %s/%s' % (a[5], b[5])
            elif ka == 'pad' and kb == 'via':
                dist = pad_dist(a[7], b[7][0], b[7][1]) - b[7][2] / 2.0
                req = CLR_VIA
                desc = '过孔↔焊盘 %s/%s' % (b[5], a[5])
            else:
                continue
            cx = a[7][2] if ka == 'pad' else a[7][0]
            cy = a[7][3] if ka == 'pad' else a[7][1]
            out.append((round(dist - req, 2), desc, round(dist, 2), req,
                        round(cx, 1), round(cy, 1)))
    out.sort()
    return out[:k], len(out)
