#!/usr/bin/env python3
"""B04-2_CONV1 等高压密板的 IC 摆放求解器（焊盘级精确）。

核心认知（来自实测，不是假设）：
  * 丝印无用 -> 只用**焊盘包络**做几何，不用 bbox。
  * DIP 焊盘中心：28脚 x±650/pitch100，y±307.1；16脚 x±350，y±144.9。
  * 焊盘包络 = 焊盘中心范围 + 焊盘直径，就是铜箔实际占位。
  * DRC 要求焊盘/走线间距 >= 5.98mil。芯片对芯片焊盘只要能过 DRC 即可，
    所以最小间隙 = DRC 最小间距（6mil），只有需要走线经过时才要更大。
  * 因此摆放目标：**零重叠 + 每个芯片周围留出走线通道**，通道大小可调。

求解策略（分层搜索，全部精确验证）：
  1. 全横放行带
  2. 全竖放列带
  3. 左竖右横（左侧窄高件竖放，右侧宽矮件横放）
  4. 上横下竖
  5. 三段式：左右两侧竖放夹中间横放
  每种都用矩形装箱 + 两两相交检测验证。

用法：
  python -I reconcile/pack_v2.py --model .work/B04-2_model2.json --gap 20
"""
from __future__ import annotations

import argparse
import json
import sys


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def dim(d, vert):
    return (d["ph"], d["pw"]) if vert else (d["pw"], d["ph"])


def rowpack(ds, xa, xb, ytop, vert, gap):
    pl, y, i = [], ytop, 0
    order = sorted(ds, key=lambda z: (-dim(z, vert)[0], -dim(z, vert)[1]))
    while i < len(order):
        row, used, hm = [], 0.0, 0.0
        while i < len(order):
            d = order[i]
            w, h = dim(d, vert)
            add = w if not row else gap + w
            if xa + used + add > xb + 1e-9:
                break
            row.append((d, w, h))
            used += add
            hm = max(hm, h)
            i += 1
        if not row:
            return None, None
        x = xa
        for d, w, h in row:
            pl.append({"des": d["des"], "v": vert, "cx": x + w / 2,
                       "cy": y - h / 2, "w": w, "h": h})
            x += w + gap
        y -= hm + gap
    return pl, y + gap


def colpack(ds, xa, ya, yb, vert, gap):
    pl, x, i = [], xa, 0
    order = sorted(ds, key=lambda z: (-dim(z, vert)[1], -dim(z, vert)[0]))
    while i < len(order):
        col, used, wm = [], 0.0, 0.0
        while i < len(order):
            d = order[i]
            w, h = dim(d, vert)
            add = h if not col else gap + h
            if ya + used + add > yb + 1e-9:
                break
            col.append((d, w, h))
            used += add
            wm = max(wm, w)
            i += 1
        if not col:
            return None, None
        y = yb
        for d, w, h in col:
            pl.append({"des": d["des"], "v": vert, "cx": x + w / 2,
                       "cy": y - h / 2, "w": w, "h": h})
            y -= h + gap
        x += wm + gap
    return pl, x - gap


def ovl(pl):
    bad = []
    for i in range(len(pl)):
        a = pl[i]
        ax0, ax1 = a["cx"] - a["w"] / 2, a["cx"] + a["w"] / 2
        ay0, ay1 = a["cy"] - a["h"] / 2, a["cy"] + a["h"] / 2
        for j in range(i + 1, len(pl)):
            b = pl[j]
            bx0, bx1 = b["cx"] - b["w"] / 2, b["cx"] + b["w"] / 2
            by0, by1 = b["cy"] - b["h"] / 2, b["cy"] + b["h"] / 2
            ox = min(ax1, bx1) - max(ax0, bx0)
            oy = min(ay1, by1) - max(ay0, by0)
            if ox > 1e-6 and oy > 1e-6:
                bad.append((a["des"], b["des"], round(ox, 1), round(oy, 1)))
    return bad


def gaps(pl):
    """相邻包络之间的实际最小间隙（用于评估走线通道）。"""
    gs = []
    for i in range(len(pl)):
        a = pl[i]
        ax0, ax1 = a["cx"] - a["w"] / 2, a["cx"] + a["w"] / 2
        ay0, ay1 = a["cy"] - a["h"] / 2, a["cy"] + a["h"] / 2
        for j in range(i + 1, len(pl)):
            b = pl[j]
            bx0, bx1 = b["cx"] - b["w"] / 2, b["cx"] + b["w"] / 2
            by0, by1 = b["cy"] - b["h"] / 2, b["cy"] + b["h"] / 2
            gx = max(bx0 - ax1, ax0 - bx1)
            gy = max(by0 - ay1, ay0 - by1)
            if gx <= 0 and gy <= 0:
                continue
            gs.append(max(gx, gy))
    return gs


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--gap", type=float, default=20.0)
    ap.add_argument("--edge", type=float, default=25.0)
    ap.add_argument("--hdr", type=float, default=215.0)
    ap.add_argument("--json")
    a = ap.parse_args()

    m = json.load(open(a.model, encoding="utf-8"))
    W, H = m["board_w"], m["board_h"]
    ics = [d for d in m["devs_pad"] if d["npin"] >= 14 and d["npin"] != 64]
    n_ic = len(ics)

    x0 = a.edge + a.hdr
    x1 = W - a.edge
    y0 = a.edge
    y1 = H - a.edge
    g = a.gap

    out("板 %.0f x %.0f   IC %d   可用 %.0f x %.0f   GAP=%.0f"
        % (W, H, n_ic, x1 - x0, y1 - y0, g))

    g28 = [d for d in ics if d["npin"] == 28]
    g20 = [d for d in ics if d["npin"] == 20]
    g16 = [d for d in ics if d["npin"] in (14, 16)]

    cand = []

    p, yb = rowpack(ics, x0, x1, y1, False, g)
    if p and yb >= y0:
        cand.append("全横放")

    p, xr = colpack(ics, x0, y0, y1, True, g)
    if p and xr <= x1:
        cand.append("全竖放")

    # 左竖右横：左侧 i 片 28 脚 + j 片 20 脚竖放
    for i in range(len(g28) + 1):
        for j in range(len(g20) + 1):
            left = g28[:i] + g20[:j]
            ls = {d["des"] for d in left}
            right = [d for d in ics if d["des"] not in ls]
            xc = x0
            pl = []
            ok = True
            if left:
                q, xr = colpack(left, xc, y0, y1, True, g)
                if q is None or xr > x1:
                    ok = False
                else:
                    pl += q
                    xc = xr + g
            if ok and right:
                q, yb = rowpack(right, xc, x1, y1, False, g)
                if q is None or yb < y0:
                    ok = False
                else:
                    pl += q
            if ok:
                cand.append("左竖%dx28+%dx20" % (i, j))

    # 上横下竖：上带 k 片 16 脚横放
    for k in range(len(g16) + 1):
        top = g16[:k]
        topd = {d["des"] for d in top}
        rest = [d for d in ics if d["des"] not in topd]
        pl = []
        ycut = y1
        if top:
            q, yb = rowpack(top, x0, x1, y1, False, g)
            if q is None:
                continue
            pl = list(q)
            ycut = min(z["cy"] - z["h"] / 2 for z in q) - g
        q2, xr = colpack(rest, x0, y0, ycut, True, g)
        if q2 is not None and xr <= x1:
            cand.append("上横%dx16" % k)

    # 三段：左竖 / 中横 / 右竖
    for i in range(len(g28) + 1):
        for k in range(len(g16) + 1):
            left = g28[:i]
            mid = g16[:k]
            ld = {d["des"] for d in left} | {d["des"] for d in mid}
            rest = [d for d in ics if d["des"] not in ld]
            if not rest:
                continue
            pl = []
            xc = x0
            ok = True
            if left:
                q, xr = colpack(left, xc, y0, y1, True, g)
                if q is None or xr > x1:
                    ok = False
                else:
                    pl += q
                    xc = xr + g
            if ok and mid:
                q, xr2 = colpack(mid, xc, y0, y1, True, g)
                if q is None or xr2 > x1:
                    ok = False
                else:
                    pl += q
                    xc = xr2 + g
            if ok and rest:
                q, yb = rowpack(rest, xc, x1, y1, False, g)
                if q is None or yb < y0:
                    ok = False
                else:
                    pl += q
            if ok:
                cand.append("左竖%dx28+中竖%dx16+右横" % (i, k))

    out("候选方案 %d 个" % len(cand))
    best = None
    for name in cand:
        # 重新构造该方案（避免存全部坐标）
        pl = build(name, ics, g28, g20, g16, x0, x1, y0, y1, g)
        if pl is None:
            continue
        ov = ovl(pl)
        cov = len({z["des"] for z in pl})
        if cov != n_ic or ov:
            continue
        gs = gaps(pl)
        mn = min(gs) if gs else 0
        nv = sum(1 for z in pl if z["v"])
        score = (round(mn, 1), -nv)
        out("  OK %-28s 竖%2d  最小间隙%.1f" % (name, nv, mn))
        if best is None or score > best[0]:
            best = (score, name, pl)

    if not best:
        out("\n!! 全部方案不可行（GAP=%.0f）" % g)
        return 2

    out("\n选定 %s" % best[1])
    pl = best[2]
    pl.sort(key=lambda z: (-z["cy"], z["cx"]))
    out("%-9s %-4s %9s %9s %7s %7s" % ("des", "rot", "cx", "cy", "w", "h"))
    for z in pl:
        out("%-9s %-4d %9.1f %9.1f %7.0f %7.0f"
            % (z["des"], 90 if z["v"] else 0, z["cx"], z["cy"], z["w"], z["h"]))
    if a.json:
        json.dump({"scheme": best[1], "placed": pl, "gap": g},
                  open(a.json, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        out("\n-> %s" % a.json)
    return 0


def build(name, ics, g28, g20, g16, x0, x1, y0, y1, g):
    """按方案名重建坐标。"""
    pl = []
    if name == "全横放":
        p, yb = rowpack(ics, x0, x1, y1, False, g)
        return p if (p and yb >= y0) else None
    if name == "全竖放":
        p, xr = colpack(ics, x0, y0, y1, True, g)
        return p if (p and xr <= x1) else None
    if name.startswith("左竖"):
        import re
        mm = re.match(r"左竖(\d+)x28\+(\d+)x20$", name)
        if mm:
            i, j = int(mm.group(1)), int(mm.group(2))
            left = g28[:i] + g20[:j]
        else:
            mm = re.match(r"左竖(\d+)x28\+中竖(\d+)x16\+右横$", name)
            if not mm:
                return None
            i, j = int(mm.group(1)), int(mm.group(2))
            left = g28[:i] + g16[:j]
            ls = {d["des"] for d in left}
            rest = [d for d in ics if d["des"] not in ls]
            xc = x0
            q, xr = colpack(left, xc, y0, y1, True, g)
            if q is None or xr > x1:
                return None
            pl = list(q)
            xc = xr + g
            q2, yb = rowpack(rest, xc, x1, y1, False, g)
            if q2 is None or yb < y0:
                return None
            return pl + q2
        ls = {d["des"] for d in left}
        rest = [d for d in ics if d["des"] not in ls]
        xc = x0
        if left:
            q, xr = colpack(left, xc, y0, y1, True, g)
            if q is None or xr > x1:
                return None
            pl = list(q)
            xc = xr + g
        if rest:
            q, yb = rowpack(rest, xc, x1, y1, False, g)
            if q is None or yb < y0:
                return None
            pl += q
        return pl
    if name.startswith("上横"):
        import re
        mm = re.match(r"上横(\d+)x16$", name)
        if not mm:
            return None
        k = int(mm.group(1))
        top = g16[:k]
        td = {d["des"] for d in top}
        rest = [d for d in ics if d["des"] not in td]
        pl = []
        ycut = y1
        if top:
            q, yb = rowpack(top, x0, x1, y1, False, g)
            if q is None:
                return None
            pl = list(q)
            ycut = min(z["cy"] - z["h"] / 2 for z in q) - g
        q2, xr = colpack(rest, x0, y0, ycut, True, g)
        if q2 is None or xr > x1:
            return None
        return pl + q2
    return None


if __name__ == "__main__":
    sys.exit(main())
