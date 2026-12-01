#!/usr/bin/env python3
"""检查布线计划与焊盘/板边的精确间隙（离线，用于定位真实 DRC 违规）。"""
import json, math, sys, collections
from pathlib import Path


def pad_signed_dist(px, py, pad):
    sh = pad.get('shape') or ['ELLIPSE', pad.get('width', 10), pad.get('height', 10)]
    kind = sh[0]
    w, h = float(sh[1]), float(sh[2])
    deg = float(sh[3]) if len(sh) > 3 else float(pad.get('rotation', 0) or 0)
    th = math.radians(deg)
    dx, dy = px - pad['x'], py - pad['y']
    u = dx * math.cos(th) + dy * math.sin(th)
    v = -dx * math.sin(th) + dy * math.cos(th)
    if kind == 'RECT':
        qx = abs(u) - w / 2.0
        qy = abs(v) - h / 2.0
        return math.hypot(max(qx, 0.0), max(qy, 0.0)) + min(max(qx, qy), 0.0)
    if kind in ('OVAL', 'ROUND'):
        a, b = w / 2.0, h / 2.0
        if a <= b:
            seg = max(b - a, 0.0)
            return math.hypot(abs(u), max(abs(v) - seg, 0.0)) - a
        seg = max(a - b, 0.0)
        return math.hypot(max(abs(u) - seg, 0.0), abs(v)) - b
    rx, ry = w / 2.0, h / 2.0
    q = math.sqrt((u * u) / (rx * rx) + (v * v) / (ry * ry))
    if q <= 1.0:
        return 0.0
    return (q - 1.0) * min(rx, ry)


def seg_pad_dist(a, b, pad):
    n = max(2, int(math.hypot(b[0] - a[0], b[1] - a[1]) * 2))
    best = 1e9
    for i in range(n + 1):
        t = i / n
        p = (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        d = pad_signed_dist(p[0], p[1], pad)
        if d < best:
            best = d
    return best


def main():
    board = sys.argv[1] if len(sys.argv) > 1 else '1'
    dump = json.load(open(f'.work/auth/b{board}_clean.json', encoding='utf-8'))
    plan_path = sys.argv[2] if len(sys.argv) > 2 else f'.work/auth/b{board}_final_plan.json'
    plan = json.load(open(plan_path, encoding='utf-8'))
    if isinstance(plan, dict):
        plan = plan.get('nets') or plan.get('lines') or []
    pads = []
    for c in dump['components']:
        for p in c['pads']:
            pads.append(dict(p, des=c['designator']))
    outline = dump.get('outline') or {}
    W = 3937.008
    H = 3228.3465
    lines = []
    LID = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}
    for netobj in plan:
        net = netobj.get('net') or ''
        for seg in netobj.get('lines') or []:
            raw = seg.get('Layer') if 'Layer' in seg else seg.get('layer')
            lines.append({'net': net,
                          'layer': LID.get(raw, raw),
                          'x1': seg.get('X1') if 'X1' in seg else seg.get('x1'),
                          'y1': seg.get('Y1') if 'Y1' in seg else seg.get('y1'),
                          'x2': seg.get('X2') if 'X2' in seg else seg.get('x2'),
                          'y2': seg.get('Y2') if 'Y2' in seg else seg.get('y2')})
    viol = []
    edge = []
    for ln in lines:
        net = ln.get('net') or ''
        layer = ln.get('layer')
        a = (float(ln['x1']), float(ln['y1']))
        b = (float(ln['x2']), float(ln['y2']))
        # 板边
        m = min(a[0], b[0], a[1], b[1], W - a[0], W - b[0], H - a[1], H - b[1])
        if m < 13.0:
            edge.append({'net': net, 'seg': [a, b], 'edge': m})
        for p in pads:
            if p.get('layer') != 12 and p.get('layer') != layer:
                continue
            if p.get('net') and net and p['net'] == net:
                continue
            bx0, bx1 = p['x'] - p['width'], p['x'] + p['width']
            by0, by1 = p['y'] - p['height'], p['y'] + p['height']
            if min(a[0], b[0]) > bx1 + 20 or max(a[0], b[0]) < bx0 - 20:
                continue
            if min(a[1], b[1]) > by1 + 20 or max(a[1], b[1]) < by0 - 20:
                continue
            d = seg_pad_dist(a, b, p)
            c = 9.0
            if d < c:
                viol.append({'net': net, 'layer': layer, 'seg': [a, b], 'pad': p['des'] + '.' + str(p['padNumber']),
                             'padnet': p.get('net'), 'dist': round(d, 3), 'padxy': [p['x'], p['y']],
                             'padwh': [p['width'], p['height']]})
    print('lines', len(lines), 'pads', len(pads))
    print('clearance violations', len(viol), 'edge violations', len(edge))
    cnt = collections.Counter((v['net'], v['pad']) for v in viol)
    for k, n in cnt.most_common(30):
        print('V', k, n)
    for v in viol[:20]:
        print(' ', v)
    for v in edge[:20]:
        print('E', v)
    json.dump({'viol': viol, 'edge': edge}, open(f'.work/auth/b{board}_plan_clearance_check.json', 'w', encoding='utf-8'), ensure_ascii=False, indent=1)


if __name__ == '__main__':
    main()
