#!/usr/bin/env python3
"""纯几何可行性：最少几块板能把全部正面器件（IC + LED）装下。

不涉及网表/接缝，只回答"物理上能不能放下"。
装箱器：BLF（bottom-left-first）+ 天际线，双序（按高降序 / 按宽降序）取优，
并做严格重叠/越界校验。IC 横放（w0 x h0）。

另外给出 LED 右列方案：LED 全部贴右侧成列，IC 区占左侧。
"""
from __future__ import annotations

import collections
import json
import math
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MODEL = os.path.join(ROOT, ".work", "auth", "B04_model.json")
GEOM = os.path.join(ROOT, ".work", "auth", "geom_real.json")

W_MIL = 100.0 * 39.3701
H_MIL = 82.0 * 39.3701
EDGE = 30.0
CONN_Y = 402.25
UW = W_MIL - 2 * EDGE
UH = H_MIL - 2 * CONN_Y
CAP = UW * UH
GAP = 16.0


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def blf(rects, uw, uh):
    """Bottom-left-first with a skyline. rects [(w,h,tag)]. Returns (ok, placed)."""
    items = sorted(rects, key=lambda z: (-z[1], -z[0]))
    sky = [(0.0, uw, 0.0)]
    placed = []
    for w, h, tag in items:
        if w > uw + 1e-6 or h > uh + 1e-6:
            return False, placed
        best = None
        for i in range(len(sky)):
            x = sky[i][0]
            if x + w > uw + 1e-6:
                continue
            y, rem, j = 0.0, w, i
            ok = True
            while rem > 1e-6:
                if j >= len(sky):
                    ok = False
                    break
                y = max(y, sky[j][2])
                rem -= sky[j][1]
                j += 1
            if not ok or y + h > uh + 1e-6:
                continue
            key = (y, x)
            if best is None or key < best[0]:
                best = (key, x, y)
        if best is None:
            return False, placed
        _, x, y = best
        new = []
        for sx, sw, sy in sky:
            if sx + sw <= x + 1e-6 or sx >= x + w - 1e-6:
                new.append((sx, sw, sy))
                continue
            if sx < x - 1e-6:
                new.append((sx, x - sx, sy))
            if sx + sw > x + w + 1e-6:
                new.append((x + w, sx + sw - (x + w), sy))
        new.append((x, w, y + h))
        new.sort()
        mg = []
        for s in new:
            if mg and abs(mg[-1][2] - s[2]) < 1e-6 and \
               abs(mg[-1][0] + mg[-1][1] - s[0]) < 1e-6:
                mg[-1] = (mg[-1][0], mg[-1][1] + s[1], mg[-1][2])
            else:
                mg.append(s)
        sky = mg
        placed.append((tag, x, y, w, h))
    return True, placed


def verify(placed, uw, uh):
    for i in range(len(placed)):
        _, x1, y1, w1, h1 = placed[i]
        if x1 < -1e-6 or y1 < -1e-6 or x1 + w1 > uw + 1e-6 or y1 + h1 > uh + 1e-6:
            return False, "越界 %s" % (placed[i],)
        for j in range(i + 1, len(placed)):
            _, x2, y2, w2, h2 = placed[j]
            if x1 < x2 + w2 - 1e-6 and x2 < x1 + w1 - 1e-6 and \
               y1 < y2 + h2 - 1e-6 and y2 < y1 + h1 - 1e-6:
                return False, "重叠 %s / %s" % (placed[i], placed[j])
    return True, ""


def try_board(rects, uw, uh):
    ok, placed = blf(rects, uw, uh)
    if not ok:
        return False, None, 0.0, 0.0
    v, _ = verify(placed, uw, uh)
    if not v:
        return False, None, 0.0, 0.0
    a = sum(w * h for _, _, _, w, h in placed)
    uh_used = max(y + h for _, x, y, w, h in placed)
    return True, placed, a, uh_used


def pack_all(items, k, uw, uh, verbose=False):
    """把 items 分到 k 块板。贪心：每板尽量装满。返回 (ok, boards)"""
    rem = list(items)
    boards = []
    for b in range(k):
        last = b == k - 1
        if last:
            ok, placed, a, uh_used = try_board(rem, uw, uh)
            if ok:
                boards.append(placed)
                rem = []
                break
            return False, boards
        # 二分找能装下的最大子集：先按面积从大到小贪心塞
        cur = []
        # 反复尝试：把 rem 中能塞进 cur 的最大件加入
        cand = sorted(range(len(rem)), key=lambda i: -(rem[i][0] * rem[i][1]))
        changed = True
        while changed:
            changed = False
            for i in cand:
                if i >= len(rem):
                    continue
                it = rem[i]
                trial = cur + [it]
                ok, _, _, _ = try_board(trial, uw, uh)
                if ok:
                    cur.append(it)
                    rem.pop(i)
                    cand = [x - (1 if x > i else 0) for x in cand if x != i]
                    changed = True
                    break
        if not cur:
            return False, boards
        ok, placed, a, uh_used = try_board(cur, uw, uh)
        if not ok:
            return False, boards
        boards.append(placed)
    return len(rem) == 0, boards


def main():
    m = json.load(open(MODEL, encoding="utf-8"))
    g = json.load(open(GEOM, encoding="utf-8"))
    dev = m["devices"]

    ics, leds = [], []
    for d in dev:
        gg = g.get(d["fp"])
        if not gg:
            continue
        if d["kind"] == "IC":
            ics.append((gg["w0"] + GAP, gg["h0"] + GAP, d["ref"]))
        elif d["kind"] == "LED":
            leds.append((gg["w0"] + GAP, gg["h0"] + GAP, d["ref"]))

    out("=" * 100)
    out("纯几何可行性（不含网表约束）")
    out("=" * 100)
    out("  净空区 %.0f x %.0f = %.4fM mil2" % (UW, UH, CAP / 1e6))
    a_ic = sum(w * h for w, h, _ in ics)
    a_led = sum(w * h for w, h, _ in leds)
    out("  IC %d 件 %.3fM   LED %d 件 %.3fM   合计 %.3fM  面积下界 %.2f 板"
        % (len(ics), a_ic / 1e6, len(leds), a_led / 1e6,
           (a_ic + a_led) / 1e6, (a_ic + a_led) / CAP))

    # A. 只装 IC（全宽）
    out("")
    out("  A. 仅 IC，全宽 %.0f x %.0f：" % (UW, UH))
    for k in range(6, 13):
        ok, boards = pack_all(ics, k, UW, UH)
        if not ok:
            out("     %2d 板  装不下" % k)
            continue
        fills = [sum(w * h for _, _, _, w, h in b) / CAP for b in boards]
        out("     %2d 板  可行  IC/板 %s  填充 %s"
            % (k, [len(b) for b in boards],
               ["%.0f%%" % (100 * f) for f in fills]))
        break

    # B. LED 右列 + IC 左区
    led_w = max(w for w, h, _ in leds)
    led_h = max(h for w, h, _ in leds)
    out("")
    out("  B. LED 贴右侧成列（列宽 %.0f，高 %.0f），IC 占左区：" % (led_w, led_h))
    per_col = int((UH + 1e-6) // led_h)
    out("     每列可放 LED %d 颗，需 %d 列 -> 每板 1 列则 %d 板容纳 %d 颗"
        % (per_col, math.ceil(len(leds) / per_col), math.ceil(len(leds) / per_col),
           math.ceil(len(leds) / per_col) * per_col))
    ic_w = UW - led_w
    for k in range(6, 14):
        nled_need = math.ceil(len(leds) / k)
        ok, boards = pack_all(ics, k, ic_w, UH)
        tag = "IC区 %.0fx%.0f" % (ic_w, UH)
        if not ok:
            out("     %2d 板  装不下（%s，LED %d/板=%d 列）" % (k, tag, nled_need,
                                                       1 if nled_need <= per_col else 2))
            continue
        caps = CAP * (ic_w / UW)
        fills = [sum(w * h for _, _, _, w, h in b) / caps for b in boards]
        out("     %2d 板  可行  LED %d/板  IC/板 %s  IC区填充 %s"
            % (k, nled_need, [len(b) for b in boards],
               ["%.0f%%" % (100 * f) for f in fills]))
        break
    return 0


if __name__ == "__main__":
    sys.exit(main())
