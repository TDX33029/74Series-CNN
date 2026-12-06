#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""评估「IC 块整体上移 N mil」的可行性（纯离线，不碰 EDA）。

## 背景

K65/K142：90~100% 的难网都连到**板底边连接器**，而底边连接器带
（y 0..431）与第一排 IC（y=444 起）之间只剩 **13 mil** 逃逸缝。
用户裁决：**把 IC 块整体上移 300 mil**（顶部有 364 mil 余量）。

## 本脚本要回答的问题

1. 每块板的正面件（IC）**上缘到顶部连接器带下缘**还有多少余量？
2. 上移 N 之后，**本体是否会与顶部连接器带重叠**？
3. 上移之后，**底部逃逸缝**变成多少？
4. 背面件（Rled/Q/Rbase）也要跟着上移吗？
   —— C2 要求驱动件与 LED 同 y，LED 在右侧固定列，**LED 不能动**；
   但驱动件若跟着 IC 上移，就会与 LED 错位 ⇒ **只能移动 IC，不能动背面件**。

usage:
  plan_shift_ic.py [--shift 300] [--boards a,b] [--apply]
"""
import argparse
import glob
import json
import os

ROOT = 'D:/Document/tempPrj/74Series-CNN'
DUMPS = os.path.join(ROOT, '.work_route_20261205/dumps')
AUTH = os.path.join(ROOT, 'tools/split_rebuild_20261126/.work/auth')

BOARD_W, BOARD_H = 3937.008, 3228.3465
# 连接器带（实测 bbox，见 AGENTS.md K27）
CONN_TOP_Y0, CONN_TOP_Y1 = 2797.766, 3188.234
CONN_BOT_Y0, CONN_BOT_Y1 = 39.77, 430.23


def log(s):
    print(s, flush=True)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument('--shift', type=int, default=300)
    ap.add_argument('--boards', default='')
    ap.add_argument('--apply', action='store_true')
    ap.add_argument('--dump', action='store_true', help='逐件明细')
    a = ap.parse_args()

    boards = [x for x in a.boards.split(',') if x]
    if not boards:
        boards = sorted(os.path.basename(p)[:-5]
                        for p in glob.glob(os.path.join(DUMPS, '*.json'))
                        if '.bak' not in p and '.capture' not in p)

    log('%-20s %8s %8s %9s %9s %8s %s'
        % ('板', 'IC上缘', '顶部余量', '上移后余量', '底部缝', '上移后', '判定'))
    log('-' * 110)
    ok_n = bad = 0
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
        # 正面件（layer 1）的 y 上界。
        # ⚠ 必须排除**所有连接器**：
        #   * J1..J4  —— 30p×2 接缝连接器（B1/B2）
        #   * Jxxxxx  —— 64 脚模块排针（B6，竖放贯穿整板 y 0.9..3227.4）
        # 漏掉 Jxxxxx 会把「IC 上缘」算成板框顶，得出「无余量」的错误结论。
        def is_conn(des):
            if not des.startswith('J'):
                return False
            rest = des[1:]
            return rest.isdigit() and len(rest) >= 1

        # C1：正面 = IC + LED。本脚本算的是「IC 块」的余量，
        # 所以必须再排除 LED（它们在最右侧单列、占满 y 全高，跟着 IC 动会毁掉 C2）。
        def is_led(c):
            des = (c.get('designator') or '').upper()
            dev = (c.get('device') or '').upper()
            return (des.startswith('LED') or 'LED' in dev
                    or dev.startswith('HLMP'))
        ic_max_y = None
        n_ic = 0
        for c in d['components']:
            des = c.get('designator') or ''
            if is_conn(des) or is_led(c):
                continue
            if c.get('layer') != 1:
                continue
            bb = c.get('bbox') or {}
            my = bb.get('maxY')
            if my is None:
                continue
            n_ic += 1
            ic_max_y = my if ic_max_y is None else max(ic_max_y, my)
        if ic_max_y is None:
            continue
        top_remain = CONN_TOP_Y0 - ic_max_y          # 上缘到顶部连接器带下缘
        after_shift = top_remain - a.shift
        # 底部逃逸缝：正面件最低 y 与下连接器带上缘之间
        ic_min_y = None
        for c in d['components']:
            des = c.get('designator') or ''
            if is_conn(des) or is_led(c):
                continue
            if c.get('layer') != 1:
                continue
            bb = c.get('bbox') or {}
            mn = bb.get('minY')
            if mn is None:
                continue
            ic_min_y = mn if ic_min_y is None else min(ic_min_y, mn)
        bot_gap = (ic_min_y - CONN_BOT_Y1) if ic_min_y is not None else None
        after_gap = (bot_gap + a.shift) if bot_gap is not None else None
        ok = after_shift >= 0
        if ok:
            ok_n += 1
        else:
            bad += 1
        log('%-20s %8.1f %8.1f %9.1f %9s %8s %s'
            % (b, ic_max_y, top_remain, after_shift,
               ('%.1f' % bot_gap) if bot_gap is not None else '-',
               ('%.1f' % after_gap) if after_gap is not None else '-',
               'OK' if ok else '❌ 越界 %.1f' % (-after_shift)))
        rows.append(dict(board=b, ic_max_y=ic_max_y, top_remain=top_remain,
                         after_shift=after_shift, bot_gap=bot_gap,
                         after_gap=after_gap, ok=ok, n_front=n_ic))
    log('-' * 110)
    log('上移 %d mil：可行 %d 块，越界 %d 块（共 %d 块）'
        % (a.shift, ok_n, bad, ok_n + bad))
    if bad:
        log('❌ 越界的板需要减小位移或改布局：')
        for r in rows:
            if not r['ok']:
                log('   %-20s 需 <= %.0f mil' % (r['board'], r['top_remain']))
    outp = os.path.join(ROOT, '.work_route_20261205/shift_feasibility.json')
    json.dump(rows, open(outp, 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
    log('明细: %s' % outp)
    return 0 if bad == 0 else 1


if __name__ == '__main__':
    raise SystemExit(main())
