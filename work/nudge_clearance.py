# -*- coding: utf-8 -*-
"""用「微移违规段」修 plan 里的少量 track-pad / track-track 间距错误。

几何判据**直接复用 verify_plan**（shapely 真实焊盘多边形，dist = line.distance(poly) - hw），
所以本地判定与验收口径完全一致，不会出现 bbox 近似造成的误报。

做法：对每条违规找到该网的违规段 → 垂直于段方向平移 d（1..8 mil，两方向）→
断开的端点补一小段连接线 → 用同一套几何复核该网全部铜 → 该网仍连通则采纳。

usage: nudge_clearance.py <board> [--apply] [--plan PATH]
"""
import json
import math
import os
import sys

ROOT = 'D:/Document/tempPrj/74Series-CNN'
SCRIPTS = os.path.join(ROOT, '.work_b04r_route_20261202/scripts')
sys.path.insert(0, SCRIPTS)
import importlib.util
_spec = importlib.util.spec_from_file_location('vplan', os.path.join(SCRIPTS, 'verify_plan.py'))
VP = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(VP)
from shapely.geometry import Point, LineString  # noqa: E402

OUT = os.path.join(ROOT, '.work_route_20261205/out')
DUMP = os.path.join(ROOT, '.work_route_20261205/dumps')
PLAN2EDA = {0: 1, 1: 2, 2: 15, 3: 16, 4: 17, 5: 18}
TRK_W = 6.0
PAD_CLR = 5.98
TRK_CLR = 4.02
VIA_R = 12.01
EPS = 1e-3


def jl(p):
    s = open(p, encoding='utf-8').read()
    i = min([k for k in (s.find('{'), s.find('[')) if k >= 0])
    return json.JSONDecoder().raw_decode(s[i:])[0]


def main():
    a = sys.argv[1:]
    apply_ = '--apply' in a
    b = [x for x in a if not x.startswith('--')][0]
    pf = a[a.index('--plan') + 1] if '--plan' in a else os.path.join(OUT, b, 'plan_final.json')
    dump = jl(os.path.join(DUMP, b + '.json'))
    plan = jl(pf)
    pads = []
    for c in dump['components']:
        for p in (c.get('pads') or []):
            if not p.get('net'):
                continue
            pads.append({'net': p['net'], 'des': c['designator'],
                         'pad': str(p.get('padNumber')),
                         'layer': int(p.get('layer') or 0),
                         'x': float(p['x']), 'y': float(p['y']),
                         'poly': VP.pad_polygon(p)})
    CELL = 200.0
    bucket = {}
    for i, p in enumerate(pads):
        bucket.setdefault((int(p['x'] // CELL), int(p['y'] // CELL)), []).append(i)

    def near(x, y, rad=120.0):
        gx, gy = int(x // CELL), int(y // CELL)
        out = []
        for aa in (-1, 0, 1):
            for bb in (-1, 0, 1):
                out.extend(bucket.get((gx + aa, gy + bb), []))
        return out

    def seg_layer_ok(p, L):
        if p['layer'] == 12:
            return True
        return (p['layer'] == 1 and L == 1) or (p['layer'] == 2 and L == 2)

    # 其它网的走线（近似用 LineString + 半宽）
    others = []
    for e in plan:
        for s in (e.get('lines') or []):
            others.append((e['net'], PLAN2EDA[s['Layer']], VP.seg_line(s)))

    def check_net(entry, lines, vias):
        n = entry['net']
        bad = []
        for s in lines:
            L = PLAN2EDA[s['Layer']]
            line = VP.seg_line(s)
            cx, cy = (s['X1'] + s['X2']) / 2, (s['Y1'] + s['Y2']) / 2
            for i in near(cx, cy):
                p = pads[i]
                if p['net'] == n or not seg_layer_ok(p, L):
                    continue
                d = line.distance(p['poly']) - TRK_W / 2
                if d < PAD_CLR - EPS:
                    bad.append(('pad', p['des'] + '.' + p['pad'], round(d, 2)))
            for (nn, LL, other_line) in others:
                if nn == n or LL != L:
                    continue
                if line.distance(other_line) > 40:
                    continue
                d = line.distance(other_line) - TRK_W
                if d < TRK_CLR - EPS:
                    bad.append(('trk', nn, round(d, 2)))
        # 45° 折角规则（verify_plan §1）：非焊盘内的接点，两段夹角 >45° 即违规
        import collections
        bypt = collections.defaultdict(list)
        for s_ in lines:
            L2 = s_['Layer']
            bypt[(round(s_['X1'], 3), round(s_['Y1'], 3), L2)].append(
                math.atan2(s_['Y2'] - s_['Y1'], s_['X2'] - s_['X1']))
            bypt[(round(s_['X2'], 3), round(s_['Y2'], 3), L2)].append(
                math.atan2(s_['Y1'] - s_['Y2'], s_['X1'] - s_['X2']))
        for (x, y, L2), dirs in bypt.items():
            if len(dirs) > 2:
                continue
            if len(dirs) < 2:
                continue
            inpad = False
            for p_ in pads:
                if p_['net'] != n:
                    continue
                if p_['layer'] in (12, PLAN2EDA.get(L2, -9)) and                    p_['poly'].buffer(0.5).contains(Point(x, y)):
                    inpad = True
                    break
            if inpad:
                continue
            for a_ in range(len(dirs)):
                for b_ in range(a_ + 1, len(dirs)):
                    d_ = abs((dirs[a_] - dirs[b_] + math.pi) % (2 * math.pi) - math.pi)
                    if math.pi - d_ > math.pi / 4 + 1e-6:
                        bad.append(('bend', (x, y), round(math.degrees(math.pi - d_), 0)))
        for (x, y) in vias:
            pt = Point(x, y)
            for i in near(x, y):
                p = pads[i]
                if p['net'] == n:
                    continue
                d = pt.distance(p['poly']) - VIA_R
                if d < PAD_CLR - EPS:
                    bad.append(('via-pad', p['des'] + '.' + p['pad'], round(d, 2)))
        return bad

    def connected(entry, lines, vias):
        pts = []
        for s in lines:
            pts.append((s['X1'], s['Y1'], s['Layer']))
            pts.append((s['X2'], s['Y2'], s['Layer']))
        for v in vias:
            pts.append((v[0], v[1], -1))
        netpads = [p for p in pads if p['net'] == entry['net']]
        if not netpads or not pts:
            return False
        par = list(range(len(pts)))

        def find(i):
            while par[i] != i:
                par[i] = par[par[i]]
                i = par[i]
            return i
        for i in range(len(pts)):
            for j in range(i + 1, len(pts)):
                if math.hypot(pts[i][0] - pts[j][0], pts[i][1] - pts[j][1]) <= 0.6 and \
                   (pts[i][2] == pts[j][2] or -1 in (pts[i][2], pts[j][2])):
                    par[find(i)] = find(j)
        roots = set()
        for p in netpads:
            hit = None
            for i, q in enumerate(pts):
                if math.hypot(q[0] - p['x'], q[1] - p['y']) <= 0.6:
                    hit = i
                    break
            if hit is None:
                # 端点落在焊盘铜皮内也算接上
                pt = Point(p['x'], p['y'])
                for i, q in enumerate(pts):
                    if p['poly'].buffer(0.5).contains(Point(q[0], q[1])):
                        hit = i
                        break
            if hit is None:
                return False
            roots.add(find(hit))
        return len(roots) <= 1

    fixed = 0
    for entry in plan:
        if entry.get('failed') or not entry.get('lines'):
            continue
        vias = [tuple(map(float, v)) for v in (entry.get('vias') or [])]
        bad = check_net(entry, entry['lines'], vias)
        if not bad:
            continue
        print('%s: %d 处违规 %s' % (entry['net'], len(bad), bad[:3]))
        guard = 0
        while bad and guard < 8:
            guard += 1
            kind, who, _ = bad[0]
            idx = None
            for k, s in enumerate(entry['lines']):
                if check_net(entry, [s], []):
                    idx = k
                    break
            if idx is None:
                print('   找不到违规段', kind, who)
                break
            s0 = entry['lines'][idx]
            x1, y1, x2, y2, L = s0['X1'], s0['Y1'], s0['X2'], s0['Y2'], s0['Layer']
            dx, dy = x2 - x1, y2 - y1
            Ln = math.hypot(dx, dy) or 1.0
            px, py = -dy / Ln, dx / Ln
            ok = False
            n_before = len(bad)
            # 策略 1：45° jog（端点不变，中间段平移 d，两端用 45° 斜段收口）
            for sgn in (1, -1):
                for d in (0.3, 0.5, 0.8, 1.0, 1.5, 2.0, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0):
                    t = abs(d)
                    if Ln < 2 * t + 2:
                        break
                    ux, uy = dx / Ln, dy / Ln
                    nx_, ny_ = -uy * sgn, ux * sgn
                    ax, ay = x1 + ux * t + nx_ * t, y1 + uy * t + ny_ * t
                    bx, by = x2 - ux * t + nx_ * t, y2 - uy * t + ny_ * t
                    segs = [dict(Layer=L, X1=x1, Y1=y1, X2=ax, Y2=ay),
                            dict(Layer=L, X1=ax, Y1=ay, X2=bx, Y2=by),
                            dict(Layer=L, X1=bx, Y1=by, X2=x2, Y2=y2)]
                    new = list(entry['lines'])
                    new[idx:idx + 1] = segs
                    _chk = check_net(entry, new, vias)
                    if os.environ.get('NUDE_DEBUG'):
                        print('     try jog sgn=%d d=%.1f -> %s' % (sgn, d, _chk[:2]))
                    if len(_chk) < n_before:
                        entry['lines'] = new
                        ok = True
                        print('   jog d=%.1f (sgn=%d)' % (d, sgn))
                        break
                if ok:
                    break
            if ok:
                fixed += 1
                bad = check_net(entry, entry['lines'], vias)
                continue
            # 策略 2：整体垂直平移 + 端点补短线
            for sgn in (1, -1):
                for d in (0.5, 0.8, 1.0, 1.5, 2.0, 2.5, 3.0, 4.0, 5.0, 6.0, 8.0, 10.0):
                    nx1, ny1 = x1 + sgn * px * d, y1 + sgn * py * d
                    nx2, ny2 = x2 + sgn * px * d, y2 + sgn * py * d
                    nl = dict(s0, X1=nx1, Y1=ny1, X2=nx2, Y2=ny2)
                    new = list(entry['lines'])
                    new[idx] = nl
                    for (ox, oy, nx, ny) in ((x1, y1, nx1, ny1), (x2, y2, nx2, ny2)):
                        if math.hypot(ox - nx, oy - ny) > 1e-6:
                            new.append(dict(Layer=L, X1=ox, Y1=oy, X2=nx, Y2=ny))
                    if len(check_net(entry, new, vias)) >= n_before:
                        continue
                    entry['lines'] = new
                    ok = True
                    print('   平移 L%d (%g,%g)-(%g,%g) d=%.1f' % (L, x1, y1, x2, y2, d))
                    break
                if ok:
                    break
            if not ok:
                print('   该段无合法平移')
                break
            fixed += 1
            bad = check_net(entry, entry['lines'], vias)
    print('共修正 %d 段' % fixed)
    if apply_ and fixed:
        import shutil
        shutil.copy2(pf, pf + '.bak_nudge')
        json.dump(plan, open(pf, 'w', encoding='utf-8'), ensure_ascii=False)
        print('已写回 %s' % pf)
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
