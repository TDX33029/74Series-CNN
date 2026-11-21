#!/usr/bin/env python3
"""精确同层焊盘间隙检查(轴对齐矩形模型)。

所有 U rot∈{0,90,180},焊盘旋转后轴对齐: OVAL/RECT/ELLIPSE 均按其
(w,h) 在 rot 后的轴向投影当作矩形(椭圆外接矩形,保守)。
两焊盘真实间隙 = sqrt(dx_over^2 + dy_over^2),
  dx_over = max(0, |cx1-cx2| - (hw1+hw2))
  dy_over = max(0, |cy1-cy2| - (hh1+hh2))
真实 DRC 阈值 0.152mm=6mil; 规划目标>=8mil。

用法: python -I precise_clearance.py <dump.json> [threshold_mil]
退出码: 0=无违规, 1=有违规(<threshold)
"""
import json, sys, math

THR = float(sys.argv[2]) if len(sys.argv) > 2 else 6.0

def pad_half(p):
    shape = p['pad']
    w = float(shape[1]); h = float(shape[2])
    rot = float(p.get('rot', p.get('rotation', 0))) % 180
    # rot≈90 => 交换 w,h (轴对齐投影)
    if abs(rot - 90) < 45:
        w, h = h, w
    return w / 2.0, h / 2.0

def net_of(p):
    return p.get('net', '')

def main():
    d = json.load(open(sys.argv[1], encoding='utf-8'))
    lay1 = []  # (des, pin, cx, cy, hw, hh, net)
    for c in d['comps']:
        if c.get('layer') != 1:
            continue
        for p in c.get('pins', []):
            hw, hh = pad_half(p)
            lay1.append((c['des'], str(p.get('n')), float(p['x']), float(p['y']),
                         hw, hh, net_of(p)))
    # 网格加速 + 只查邻近
    lay1.sort(key=lambda t: (t[2], t[3]))
    bad = []
    N = len(lay1)
    for i in range(N):
        d1 = lay1[i]
        for j in range(i + 1, N):
            d2 = lay1[j]
            # x已排序,超出范围提前退出(最大半宽和约40mil,留100mil)
            if d2[2] - d1[2] > 120:
                break
            if abs(d2[3] - d1[3]) > 120:
                continue
            if d1[6] and d1[6] == d2[6]:
                continue  # 同网络不算Clearance
            dxo = max(0.0, abs(d1[2] - d2[2]) - (d1[4] + d2[4]))
            dyo = max(0.0, abs(d1[3] - d2[3]) - (d1[5] + d2[5]))
            gap = math.hypot(dxo, dyo)
            if gap < THR:
                bad.append((gap, d1, d2))
    bad.sort(key=lambda x: x[0])
    print('精确同层焊盘间隙检查 threshold=%.1fmil, 违规 %d 对:' % (THR, len(bad)))
    for gap, a, b in bad:
        print('  %6.2fmil  %s_%s(%s) <-> %s_%s(%s)  xy=(%.0f,%.0f)/(%.0f,%.0f)' %
              (gap, a[0], a[1], a[6], b[0], b[1], b[6], a[2], a[3], b[2], b[3]))
    if any(x[1][0] != x[2][0] for x in bad[:1]):
        pass
    sys.exit(1 if bad else 0)

if __name__ == '__main__':
    main()
