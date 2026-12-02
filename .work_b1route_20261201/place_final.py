#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""力导向理想位置 + 真实尺寸装箱 = 可落地的重排方案。

力导向只管"想靠多近"，装箱负责"真的放得下"：
  * 候选点按到理想位置的距离排序（贪心）
  * 逐个放置，检查同层本体不重叠、跨层焊盘 >= 6 mil、不压连接器带
  * 放不下就退到更远的候选点
"""
import json, io, sys, math, collections, argparse
sys.stdout.reconfigure(encoding='utf-8', errors='replace')

A = r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201'
BOARD_W, BOARD_H = 3937.008, 3228.3465
GAP = 10.0          # 同层本体最小间隙
CROSS_GAP = 6.0     # 跨层焊盘最小间隙
CONN_X0, CONN_X1 = 440.0, 3495.0
CONN_YLO, CONN_YHI = 20.0, 450.0
CONN_YLO2, CONN_YHI2 = 2778.0, 3210.0


def in_conn_band(x, y, w, h):
    if x + w/2 < CONN_X0 or x - w/2 > CONN_X1:
        return False
    if y + h/2 > CONN_YLO and y - h/2 < CONN_YHI:
        return True
    if y + h/2 > CONN_YLO2 and y - h/2 < CONN_YHI2:
        return True
    return False


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--model', default=A + r'\b1_model.json')
    ap.add_argument('--ideal', default=A + r'\b1_replan.json')
    ap.add_argument('--out', default=A + r'\b1_place_final.json')
    a = ap.parse_args()

    model = json.load(io.open(a.model, encoding='utf-8'))
    ideal = json.load(io.open(a.ideal, encoding='utf-8'))['moves']
    comps = {c['designator']: c for c in model['components']}

    FIXED = set(d for d in comps if d.startswith('LED')) | {'J1'}

    # TH 焊盘表（跨层冲突源）
    th = []
    for c in model['components']:
        for p in c['pads']:
            if p['layer'] == 12:
                sh = p['shape']; pw, ph = sh[1], sh[2]
                rot = int(round(p.get('rotation') or 0)) % 360
                if rot in (90, 270):
                    pw, ph = ph, pw
                th.append((p['x'], p['y'], pw, ph))

    placed = {}      # des -> (x,y,w,h,layer)
    for d in FIXED:
        c = comps[d]; b = c['bbox']
        placed[d] = ((b['minX']+b['maxX'])/2, (b['minY']+b['maxY'])/2,
                     b['maxX']-b['minX'], b['maxY']-b['minY'], c['layer'])

    def ok(d, x, y, w, h, layer):
        if x-w/2 < 8 or x+w/2 > BOARD_W-8 or y-h/2 < 8 or y+h/2 > BOARD_H-8:
            return False
        if in_conn_band(x, y, w, h):
            return False
        for e, (ex, ey, ew, eh, el) in placed.items():
            if el != layer:
                continue
            if abs(x-ex) < (w+ew)/2 + GAP and abs(y-ey) < (h+eh)/2 + GAP:
                return False
        if layer == 2:
            for (px, py, pw, ph) in th:
                dx = max(abs(x-px)-pw/2-w/2, 0.0)
                dy = max(abs(y-py)-ph/2-h/2, 0.0)
                if math.hypot(dx, dy) < CROSS_GAP:
                    return False
        return True

    # 需要放置的器件，按"理想位置到原位置移动量"排序（大移动先放，空间更宽裕）
    todo = [d for d in ideal if d not in FIXED]
    todo.sort(key=lambda d: -math.hypot(ideal[d]['x']-ideal[d]['old'][0],
                                        ideal[d]['y']-ideal[d]['old'][1]))

    fails = []
    for d in todo:
        v = ideal[d]
        w, h = v['w'], v['h']
        layer = comps[d]['layer']
        tx, ty = v['x'], v['y']
        best = None
        # 由近及远搜索
        for rad in (0, 20, 40, 70, 110, 160, 220, 300, 400, 520, 660, 820, 1000):
            n = max(1, int(2*math.pi*rad/24)) if rad else 1
            for i in range(n):
                ang = 2*math.pi*i/max(n, 1) if rad else 0
                x = tx + rad*math.cos(ang)
                y = ty + rad*math.sin(ang)
                if ok(d, x, y, w, h, layer):
                    best = (x, y)
                    break
            if best:
                break
        if best:
            placed[d] = (best[0], best[1], w, h, layer)
        else:
            # 退回原位置
            b = comps[d]['bbox']
            ox, oy = (b['minX']+b['maxX'])/2, (b['minY']+b['maxY'])/2
            placed[d] = (ox, oy, w, h, layer)
            fails.append(d)

    # 计算新方案的 MST
    pads = collections.defaultdict(list)
    for c in model['components']:
        for p in c['pads']:
            if p['net']:
                pads[p['net']].append((c['designator'], p['x'], p['y']))

    def mst(pts):
        k = len(pts)
        if k < 2: return 0.0
        dd = [math.hypot(pts[i][0]-pts[0][0], pts[i][1]-pts[0][1]) for i in range(k)]
        dd[0] = -1; tot = 0
        for _ in range(k-1):
            m = min(range(k), key=lambda i: dd[i] if dd[i] >= 0 else 1e19)
            tot += dd[m]; dd[m] = -1
            for i in range(k):
                if dd[i] >= 0:
                    nd = math.hypot(pts[i][0]-pts[m][0], pts[i][1]-pts[m][1])
                    if nd < dd[i]: dd[i] = nd
        return tot

    # 器件位移近似：焊盘随器件平移
    newp = {}
    for n, ps in pads.items():
        if n in ('GND', '+5V', '+VLED'): continue
        pts = []
        for (des, px, py) in ps:
            ox, oy = ((comps[des]['bbox']['minX']+comps[des]['bbox']['maxX'])/2,
                      (comps[des]['bbox']['minY']+comps[des]['bbox']['maxY'])/2)
            nx, ny = placed[des][0], placed[des][1]
            pts.append((px + nx-ox, py + ny-oy))
        newp[n] = pts
    total = sum(mst(v) for v in newp.values())
    before = 205985.0
    print('放置成功 %d / %d，退回原位 %d 个: %s'
          % (len(todo)-len(fails), len(todo), len(fails), fails), flush=True)
    print('新方案 MST 总长 %.0f mil = %.2f m  (原 %.2f m, -%.1f%%)'
          % (total, total/39370, before/39370, 100*(before-total)/before), flush=True)

    out = {d: dict(x=round(placed[d][0], 2), y=round(placed[d][1], 2))
           for d in placed if d not in FIXED}
    json.dump(out, io.open(a.out, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('[out]', a.out, len(out), 'moves')


if __name__ == '__main__':
    main()
