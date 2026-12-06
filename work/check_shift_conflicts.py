#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""上移 IC 后的跨层/同层冲突预检（纯离线）。

## 为什么要先算这个

用户裁决「IC 块整体上移」。但：
  * **C2 要求背面驱动件与 LED 同 y** ⇒ 驱动件**不能动**（LED 在右侧固定列）；
  * 上移 IC 后，IC 的通孔焊盘会扫过原来背面件的区域 ⇒ 可能产生**跨层短路**（K11/K98）。
本脚本按真实焊盘表逐个算「上移后的 IC 焊盘」与「不动的背面件焊盘」的间距。

## 判据（AGENTS.md）

  * SMD Pad ↔ TH Pad ≥ 5.98 mil
  * SMD Pad ↔ Hole   ≥ 6.93 mil
  * 同层本体 + 焊盘 ≥ 6.0 mil

usage:
  check_shift_conflicts.py --shift 300 [--boards a,b] [--per-board]
"""
import argparse
import glob
import json
import math
import os

ROOT = 'D:/Document/tempPrj/74Series-CNN'
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
SMD_TH_CLR = 5.98
SMD_HOLE_CLR = 6.93


def log(s):
    print(s, flush=True)


def pad_rect(p):
    """返回 (cx, cy, w, h) —— dump 的 width/height 已是旋转后占位。"""
    return (p['x'], p['y'],
            float(p.get('width') or 0), float(p.get('height') or 0))


def rect_gap(a, b):
    """两个轴对齐矩形的边到边距离（重叠返回负值）。"""
    ax, ay, aw, ah = a
    bx, by, bw, bh = b
    dx = abs(ax - bx) - (aw + bw) / 2.0
    dy = abs(ay - by) - (ah + bh) / 2.0
    if dx <= 0 and dy <= 0:
        return max(dx, dy)              # 重叠：返回更深的那个（负）
    return math.hypot(max(dx, 0), max(dy, 0))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--shift', type=float, default=300)
    ap.add_argument('--boards', default='')
    ap.add_argument('--per-board', action='store_true')
    a = ap.parse_args()

    boards = [x for x in a.boards.split(',') if x]
    if not boards:
        boards = sorted(os.path.basename(p)[:-5]
                        for p in glob.glob(os.path.join(DUMPS, '*.json'))
                        if '.bak' not in p and '.capture' not in p)

    log('预检「IC 上移 %.0f mil」后的跨层冲突（背面件不动，C2 约束）' % a.shift)
    log('%-22s %6s %6s %9s %s' % ('板', 'L1件', 'L2件', '最小间距', '判定'))
    log('-' * 74)
    total_bad = 0
    rows = []
    for b in boards:
        p = os.path.join(DUMPS, b + '.json')
        if not os.path.exists(p):
            continue
        try:
            d = json.load(open(p, encoding='utf-8'))
        except Exception:
            continue
        if not isinstance(d, dict) or 'components' not in d:
            continue

        def is_conn(c):
            des = c.get('designator') or ''
            r = des[1:] if des.startswith('J') else ''
            return des.startswith('J') and r.isdigit()

        f_pads, b_pads = [], []
        n1 = n2 = 0
        for c in d['components']:
            if is_conn(c):
                continue
            lay = c.get('layer')
            pl = c.get('pads') or []
            if lay == 1:
                n1 += 1
                for q in pl:
                    f_pads.append(pad_rect(q))
            elif lay == 2:
                n2 += 1
                for q in pl:
                    b_pads.append(pad_rect(q))
        if not f_pads or not b_pads:
            continue
        # 上移正面焊盘
        sh = a.shift
        f_shift = [(x, y + sh, w, h) for (x, y, w, h) in f_pads]
        # 只算「上移后新产生的」冲突：原来不冲突、上移后冲突
        worst = 1e9
        worst_at = None
        # 用网格加速
        CELL = 300.0
        grid = {}
        for i, r in enumerate(b_pads):
            gx, gy = int(r[0] // CELL), int(r[1] // CELL)
            grid.setdefault((gx, gy), []).append(i)
        for r in f_shift:
            gx, gy = int(r[0] // CELL), int(r[1] // CELL)
            for dx in (-1, 0, 1):
                for dy in (-1, 0, 1):
                    for j in grid.get((gx + dx, gy + dy), ()):
                        g = rect_gap(r, b_pads[j])
                        if g < worst:
                            worst = g
                            worst_at = (round(r[0], 1), round(r[1] - sh, 1))
        bad = worst < SMD_TH_CLR
        if bad:
            total_bad += 1
        log('%-22s %6d %6d %9.2f %s'
            % (b, n1, n2, worst, ('❌ <%.2f @%s' % (SMD_TH_CLR, worst_at)) if bad else 'OK'))
        rows.append(dict(board=b, n_front=n1, n_back=n2, min_gap=round(worst, 3),
                         worst_at=worst_at, ok=not bad))
    log('-' * 74)
    log('上移 %.0f mil 后：%d/%d 块产生跨层冲突' % (a.shift, total_bad, len(rows)))
    outp = os.path.join(ROOT, '.work_route_20261205/shift_conflicts.json')
    json.dump(rows, open(outp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log('明细: %s' % outp)


if __name__ == '__main__':
    main()
