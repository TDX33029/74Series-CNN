#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""修复 dump 里「OVAL/ELLIPSE 焊盘被压成正方形」的尺寸损失（K131）。

## 现象（B05A_POOL1_b2，2026-12-06 实测）

同一个 DIP 封装里：
    pad1  shape = ["RECT", 78.7, 59.1]   w=59.10 h=78.70   ← 正确（胶囊的长短轴都在）
    pad2  shape = ["OVAL", 78.7, 78.7]   w=78.70 h=78.70   ← 短轴被抬成 78.7，胶囊塌成圆
真实封装是 `OVAL 59.055 × 78.74` 的胶囊（`pad_templates.json` 的
`DIP-14_L20.0-W7.6-P2.54-LS7.6-BL`）。

## 判据（不是猜，是焊盘几何恒等式）

**同一个封装内所有 TH 焊盘的铜尺寸是相同的** —— pad1 是 RECT，
它把长短轴完整保留了。所以 OVAL 的真值 = 同封装 RECT 焊盘的 (w,h)。

## 后果

布线器把焊盘当「直径 78.7 的圆」，而真实是「78.7 长 × 59.1 宽」的胶囊。
EDA DRC 反算（B05A_b2 的 `DATA4 ↔ U5030.5`）：
    点 (1520,450) 到胶囊面 = sqrt(23² + (33.5−9.8)²) − 29.55 = 3.48
    减走线半宽 3.0 ⇒ **0.48 mil**，与 EDA 实测 **0.4676** 吻合。
⇒ 用胶囊模型才能复现 EDA 的判据。

## 修法

只改 `shape[1]/shape[2]` **和** `width/height`（K82：路由器读 `shape`，
校验器读 `width/height`，两者必须同时改）。

usage:
  fix_oval_squash.py <board> [--apply]
"""
import json
import os
import shutil
import sys
import time

ROOT = 'D:/Document/tempPrj/74Series-CNN'
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')


def log(s):
    print('[%s] %s' % (time.strftime('%H:%M:%S'), s), flush=True)


def main():
    args = [a for a in sys.argv[1:] if not a.startswith('--')]
    apply_ = '--apply' in sys.argv
    if not args:
        log('usage: fix_oval_squash.py <board> [--apply]')
        return 2
    board = args[0]
    p = os.path.join(DUMPS, board + '.json')
    d = json.load(open(p, encoding='utf-8'))

    fixed = 0
    touched_comps = 0
    for c in d['components']:
        pads = c.get('pads') or []
        rect = None
        for q in pads:
            sh = q.get('shape') or []
            if sh[:1] == ['RECT'] and len(sh) >= 3:
                rect = q
                break
        if rect is None:
            continue
        rsh = rect.get('shape') or []
        # RECT 的 width/height 有时是未旋转值、shape 是旋转后的（或反之）。
        # 取两者里「明显非方」的那一组作为胶囊长短轴真值。
        cand = [(float(rect.get('width') or 0), float(rect.get('height') or 0)),
                (float(rsh[1]), float(rsh[2]))]
        rw, rh = max(cand, key=lambda t: abs(t[0] - t[1]))
        # 只有 RECT 明显是胶囊（长短轴不等）才有参考价值
        if abs(rw - rh) < 1.0:
            continue
        # OVAL 的 shape 里两个轴就是 RECT 的两个轴（同朝向），
        # 用 width/height 一侧的朝向（旋转后）
        ow, oh = float(rect.get('width') or rw), float(rect.get('height') or rh)
        n = 0
        for q in pads:
            sh = q.get('shape') or []
            if not sh or sh[0] not in ('OVAL', 'ELLIPSE'):
                continue
            w = float(q.get('width') or 0)
            h = float(q.get('height') or 0)
            if abs(w - h) > 0.01:
                continue                       # 已经是胶囊/椭圆，不动
            # 塌陷后保留的可能是短轴（59.1）也可能是长轴（78.7），两者都认
            if abs(w - max(rw, rh)) > 2.0 and abs(w - min(rw, rh)) > 2.0:
                continue                       # 尺寸对不上，不猜
            q['width'], q['height'] = ow, oh
            if len(sh) >= 3:
                # shape 用 RECT 的 shape 值（未旋转朝向，与 OVAL 一致）
                sh[1], sh[2] = float(rsh[1]), float(rsh[2])
            q['shape'] = sh
            fixed += 1
            n += 1
        if n:
            touched_comps += 1
            log('  %-8s 真值=%.2fx%.2f  OVAL 修复 %d 个' % (c['designator'], ow, oh, n))

    log('%s：修复 OVAL 焊盘 %d 个（%d 个封装）' % (board, fixed, touched_comps))
    if not fixed:
        return 0
    if not apply_:
        log('  (dry) 加 --apply 才写回')
        return 0
    bak = p + '.bak_oval_%s' % time.strftime('%Y%m%d_%H%M%S')
    shutil.copy2(p, bak)
    json.dump(d, open(p, 'w', encoding='utf-8'), ensure_ascii=False)
    log('  ✅ 已写回（备份 %s）' % os.path.basename(bak))
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
