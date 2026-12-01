#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""把计划端点精确吸附到焊盘真实中心（保留浮点精度），并保持 H/V/45°。

根因（实测）：plan-apply 会把坐标截断成整数，导致端点偏 2 mil，
EDA 判不连通 → 354 个 Connection Error。pcb track 保留浮点，所以改走逐条写入。

吸附规则：
  1. 端点若在焊盘中心 3 mil 内 -> 直接改成焊盘真实中心（浮点原值）
  2. 吸附后若该段角度合法（H/V/45）-> 保留
  3. 若角度不合法 -> 给这条链插入一个小折线（先沿原方向走到焊盘，
     再补一段 H/V），保证每段合法且端点精确落在焊盘中心
"""
import json, io, math, sys, collections
sys.stdout.reconfigure(encoding='utf-8', errors='replace')
sys.path.insert(0, r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201')
from verify_plan import pt_pad_dist

A = r'D:\Document\tempPrj\74Series-CNN\.work_b1route_20261201'
TOL = 6.0        # 端点与焊盘中心的吸附半径


def legal(x1, y1, x2, y2, eps=1e-6):
    ax, ay = abs(x2 - x1), abs(y2 - y1)
    return ax < eps or ay < eps or abs(ax - ay) < eps


def main():
    plan = json.load(io.open(A + r'\b1_plan_beauty3.json', encoding='utf-8'))
    model = json.load(io.open(A + r'\b1_model.json', encoding='utf-8'))

    # 每个网 -> 焊盘 (真实中心, 尺寸)
    pads = collections.defaultdict(list)
    for c in model['components']:
        for p in c['pads']:
            if p['net']:
                pads[p['net']].append(dict(des=c['designator'], pad=p['padNumber'],
                                           x=p['x'], y=p['y'], layer=p['layer'],
                                           shape=p['shape']))

    def snap(net, x, y):
        """返回 (新x,新y, 是否吸附)"""
        best, bd = None, 1e9
        for p in pads.get(net, ()):
            d = math.hypot(x - p['x'], y - p['y'])
            if d < bd:
                bd, best = d, p
        if best is not None and bd <= TOL:
            return best['x'], best['y'], True
        return x, y, False

    out = []
    snapped = 0
    fixup = 0
    for e in plan:
        net = e['net']
        keep_lines = []
        for l in e['lines']:
            x1, y1, x2, y2 = l['X1'], l['Y1'], l['X2'], l['Y2']
            nx1, ny1, s1 = snap(net, x1, y1)
            nx2, ny2, s2 = snap(net, x2, y2)
            if s1 or s2:
                snapped += 1
            if legal(nx1, ny1, nx2, ny2):
                keep_lines.append(dict(Layer=l['Layer'], X1=nx1, Y1=ny1, X2=nx2, Y2=ny2))
            else:
                # 插入补偿折线：先用原斜率走到原终点方向，再 H/V 收尾
                dx, dy = nx2 - nx1, ny2 - ny1
                adx, ady = abs(dx), abs(dy)
                d = min(adx, ady)
                mx, my = nx1 + math.copysign(d, dx), ny1 + math.copysign(d, dy)
                if legal(nx1, ny1, mx, my) and legal(mx, my, nx2, ny2):
                    keep_lines.append(dict(Layer=l['Layer'], X1=nx1, Y1=ny1, X2=mx, Y2=my))
                    keep_lines.append(dict(Layer=l['Layer'], X1=mx, Y1=my, X2=nx2, Y2=ny2))
                    fixup += 1
                else:
                    keep_lines.append(dict(Layer=l['Layer'], X1=nx1, Y1=ny1, X2=nx2, Y2=ny2))
                    fixup += 1
        e['lines'] = keep_lines
        out.append(e)

    bad = sum(1 for e in out for l in e['lines']
              if not legal(l['X1'], l['Y1'], l['X2'], l['Y2']))
    zero = sum(1 for e in out for l in e['lines']
               if abs(l['X1'] - l['X2']) < 1e-9 and abs(l['Y1'] - l['Y2']) < 1e-9)
    print('snapped endpoints: %d   fixup segments: %d' % (snapped, fixup))
    print('illegal angle segs: %d   zero-length segs: %d' % (bad, zero))
    print('total segs: %d  vias: %d' % (sum(len(e['lines']) for e in out),
                                        sum(len(e['vias']) for e in out)))
    json.dump(out, io.open(A + r'\b1_plan_exact.json', 'w', encoding='utf-8'),
              ensure_ascii=False)
    print('[out] b1_plan_exact.json')


if __name__ == '__main__':
    main()
