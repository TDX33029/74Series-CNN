#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""修「背面 SMD 焊盘压正面 DIP 通孔焊盘」的跨层间距（K11 的 3.85 mil 案例）。

2026-12-05 全批扫描结果：只有 7 块板、8 处不足 5.98 mil，且**位置模式完全一致**——
背面驱动电阻落在 x∈[438,519]、y≈530（板左下角），正对正面 DIP 的第 1/4/5/16 脚。
根因是装箱器在这个「连接器带下沿 + IC 首行」的夹角上少留了余量。

处置：把这几颗电阻**沿 +y 平移**（实测 dy=+20 时背面无任何重叠，也不碰 LED），
它们连的都是电源网（+5V/GND）或已失败的信号网，所以不会破坏已布的信号铜。
唯一例外：`LEDPWR_A` 有走线，移动后必须把该网标回 failed 让布线器重布。

用法：
  sweep_xlayer.py --scan            # 只扫描报告
  sweep_xlayer.py --apply --dry     # 打印将做的移动
  sweep_xlayer.py --apply           # 改 pcb_bN.json（装箱定稿），后续按 G1 重跑
"""
import json
import math
import os
import sys

ROOT = 'D:/Document/tempPrj/74Series-CNN'
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
OUT1 = os.path.join(ROOT, '.work_route_20261205/out')
MOVES = os.path.join(ROOT, '.work_route_20261205/xlayer_moves.json')


def box(p):
    sh = p.get('shape') or []
    w = (sh[1] if len(sh) > 1 else p.get('width')) or 0
    h = (sh[2] if len(sh) > 2 else p.get('height')) or 0
    return p['x'] - w / 2, p['y'] - h / 2, p['x'] + w / 2, p['y'] + h / 2


def gap(a, b):
    dx = max(0, max(a[0] - b[2], b[0] - a[2]))
    dy = max(0, max(a[1] - b[3], b[1] - a[3]))
    return math.hypot(dx, dy)


def scan():
    out = []
    for f in sorted(os.listdir(DUMPS)):
        if not f.endswith('.json') or '.capture' in f or '.bak' in f:
            continue
        b = f[:-5]
        try:
            d = json.load(open(os.path.join(DUMPS, f), encoding='utf-8'))
        except Exception:
            continue
        front, back = [], []
        for c in d.get('components', []):
            des = c.get('designator') or ''
            # 连接器 J1~J4 正反面必须**焊盘重合**（B3/B8 规则，K13），
            # 那不是违规，是设计意图 —— 必须排除，否则全批 46 块都会误报。
            if des[:1] == 'J' and des[1:2].isdigit():
                continue
            for p in c.get('pads', []):
                if not isinstance(p.get('x'), (int, float)):
                    continue
                (back if c.get('layer') == 2 else front).append((box(p), c, p))
        bad = []
        for bb, bc, bp in back:
            for fb, fc, fp in front:
                g = gap(bb, fb)
                if g < 5.98:
                    bad.append({'gap': round(g, 2), 'back': bc.get('designator'),
                                'back_pad': bp.get('padNumber'), 'front': fc.get('designator'),
                                'front_pad': fp.get('padNumber')})
        if bad:
            out.append({'board': b, 'cases': bad})
    return out


def neighbour_ok(comp, others, dx, dy):
    """该件沿 +dy 平移后是否安全？

    必须同时满足三件事，缺一条都会出问题：
      1) 不撞其它**背面**件（同层本体）
      2) 不压进连接器带（y<444 / y>2784 是上下两条连接器区）
      3) **背面焊盘不与任何正面通孔焊盘 <5.98 mil**（K11 跨层短路）
    第 3 条最容易漏：DIP 脚距 100 mil，随手平移 40 正好踩到**下一颗脚**，
    看起来「换了个位置」，实测仍是 0.00 mil（B06A_b2 的 R241 就是这样
    先被判「安全」、复核时才暴出 0.00 的）。所以必须真的按焊盘算。
    """
    bb = comp['bbox']
    nb = (bb['minX'] + dx, bb['minY'] + dy, bb['maxX'] + dx, bb['maxY'] + dy)
    if nb[1] < 444 or nb[3] > 3228.346 - 444:
        return False
    for c in others:
        if c is comp or c.get('layer') != 2:
            continue
        cb = c['bbox']
        if cb['minX'] < nb[2] and nb[0] < cb['maxX'] and cb['minY'] < nb[3] and nb[1] < cb['maxY']:
            return False
    for p in comp.get('pads', []):
        if not isinstance(p.get('x'), (int, float)):
            continue
        q = dict(p)
        q['x'] = p['x'] + dx
        q['y'] = p['y'] + dy
        pb = box(q)
        for c in others:
            if c.get('layer') == 2:
                continue
            des = c.get('designator') or ''
            if des[:1] == 'J' and des[1:2].isdigit():
                continue
            for fp in c.get('pads', []):
                if not isinstance(fp.get('x'), (int, float)):
                    continue
                if gap(pb, box(fp)) < 7.0:       # 5.98 + 1 mil 余量
                    return False
    return True


def plan_moves(cases):
    moves = []
    for item in cases:
        b = item['board']
        d = json.load(open(os.path.join(DUMPS, b + '.json'), encoding='utf-8'))
        comps = d.get('components', [])
        des = sorted({c['back'] for c in item['cases']})
        for name in des:
            comp = next((c for c in comps if c.get('designator') == name), None)
            if not comp:
                continue
            # 二维寻位。为什么必须二维：竖放的 DIP-16 两列通孔焊盘在
            # x=248 / x=538，背面电阻若正好压右列（x 438..519），
            # **沿 y 怎么移都还在那一列上**（脚距 100，栅格 40，必然踩脚）；
            # 正确解是横向挪到两列之间（DIP 塑料本体区，无焊盘）。
            base_x, base_y = comp['x'], comp['y']
            best = None
            for dd in (40, -40, 80, -80, 120, -120, 160, -160):
                for axis in ('x', 'y'):
                    dx, dy = (dd, 0) if axis == 'x' else (0, dd)
                    if neighbour_ok(comp, comps, dx, dy):
                        # 位移越小越好
                        if best is None or abs(dd) < abs(best[0]):
                            best = (dd if axis == 'x' else 0,
                                    dd if axis == 'y' else 0)
            if best is None:
                print('  !! %s %s 找不到安全位移，跳过' % (b, name))
                continue
            dx, dy = best
            nets = [p.get('net') for p in comp.get('pads', []) if p.get('net')]
            moves.append({'board': b, 'designator': name, 'dx': dx, 'dy': dy,
                          'nets': nets,
                          'old': [round(base_x, 2), round(base_y, 2)],
                          'new': [round(base_x + dx, 2), round(base_y + dy, 2)]})
    return moves


def main():
    cases = scan()
    print('== 跨层焊盘 <5.98 mil 的板：%d' % len(cases))
    for c in cases:
        print('  %-18s %s' % (c['board'], c['cases']))
    if '--scan' in sys.argv or '--apply' not in sys.argv:
        return 0
    moves = plan_moves(cases)
    print('== 计划微移 %d 颗背面电阻' % len(moves))
    for m in moves:
        print('  %-18s %-6s dx%+4.0f dy%+5.0f  (%.0f,%.0f -> %.0f,%.0f)  网=%s'
              % (m['board'], m['designator'], m['dx'], m['dy'],
                 m['old'][0], m['old'][1], m['new'][0], m['new'][1], m['nets']))
    json.dump(moves, open(MOVES, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    print('  已写 %s' % MOVES)
    print('  注意：这是**装箱定稿层**的改动，按 G1 必须重跑装箱+verify_layout 才能应用。')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
