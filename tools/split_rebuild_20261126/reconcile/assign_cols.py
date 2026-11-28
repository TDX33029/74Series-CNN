#!/usr/bin/env python3
"""B04-2 八列结构下的**最优列分配** —— 结构固定，只优化归属。

已实测确认的结构（GAP=10，零重叠，总宽 3640 < 可用 3672）：
  列0,1: 685宽  各放 2 片 ROM(28脚)      4 片 -> 2 列
  列2,3: 384宽  各放 3 片 574(20脚)      6 片 -> 2 列
  列4,5: 363宽  各放 4 片 16脚           8 片
  列6:   353宽  4 片 16脚                 4 片 -> 共 15 片 16脚
  列7:   353宽  3 片 16脚                 3 片

自由度很小：
  ROM  4 片分 2 列 (2/2)      -> C(4,2)/2 = 3 种
  574  6 片分 2 列 (3/3)      -> C(6,3)/2 = 10 种
  16脚 15 片分 4 列 (4/4/4/3) -> 15!/(4!4!4!3!)/4! 量级，用贪心+局部搜索

目标: Σ w(a,b) * |col(a)-col(b)| 最小
同时保证 Σ 高度不超列容量。

用法:
  python -I reconcile/assign_cols.py --model .work/B04-2_model2.json
"""
from __future__ import annotations

import collections
import itertools
import json
import random
import sys


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


GAP = 10.0
EDGE = 25.0
HDR = 215.0


def main():
    a_model = sys.argv[1] if len(sys.argv) > 1 else ".work/B04-2_model2.json"
    m = json.load(open(a_model, encoding="utf-8"))
    ics = [d for d in m["devs_pad"] if d["npin"] >= 14 and d["npin"] != 64]
    dims = {d["des"]: (d["ph"], d["pw"]) for d in ics}   # 竖放 (宽, 高)
    names = [d["des"] for d in ics]
    Wb = m["board_w"]
    Hb = m["board_h"]
    H = Hb - 2 * EDGE
    UW = Wb - 2 * EDGE - HDR

    # 分档
    rom = [n for n in names if dims[n][0] > 600]
    d20 = [n for n in names if 370 < dims[n][0] <= 600]
    d16 = [n for n in names if dims[n][0] <= 370]
    out("ROM %d  20脚 %d  16脚 %d" % (len(rom), len(d20), len(d16)))
    for grp, nm in ((rom, "ROM"), (d20, "20脚"), (d16, "16脚")):
        if grp:
            out("  %s 尺寸: 宽%.1f 高%.1f"
                % (nm, dims[grp[0]][0], dims[grp[0]][1]))

    # 列容量
    def colstats(col):
        w = max(dims[n][0] for n in col) if col else 0
        h = sum(dims[n][1] for n in col) + GAP * (len(col) - 1)
        return w, h

    # 16脚列划分：15 片 -> 4 列 (4/4/4/3)
    # 宽度: 363 宽的(5片) + 353 宽的(10片)
    w363 = [n for n in d16 if dims[n][0] > 358]
    w353 = [n for n in d16 if dims[n][0] <= 358]
    out("  16脚细分: 363宽 %d 片, 353宽 %d 片" % (len(w363), len(w353)))

    # 连接权重
    idx = set(names)
    wt = collections.Counter()
    for nm_, mem in m["nets"].items():
        if nm_ in ("GND", "+5V", "+VLED"):
            continue
        ds = {a for a, b in mem if a in idx}
        for a, b in itertools.combinations(sorted(ds), 2):
            wt[(a, b)] += 1

    def cost(cols):
        pos = {}
        for i, c in enumerate(cols):
            for n in c:
                pos[n] = i
        return sum(v * abs(pos[a] - pos[b]) for (a, b), v in wt.items()
                   if a in pos and b in pos)

    # ---- 枚举 ROM 分配 (3) x 20脚分配 (10) ----
    rom_splits = []
    for c in itertools.combinations(rom, 2):
        rest = [n for n in rom if n not in c]
        key = tuple(sorted([tuple(sorted(c)), tuple(sorted(rest))]))
        if key not in [tuple(sorted([tuple(sorted(x)), tuple(sorted(y))]))
                       for x, y in rom_splits]:
            rom_splits.append((list(c), rest))
    out("\nROM 分配 %d 种" % len(rom_splits))

    d20_splits = []
    for c in itertools.combinations(d20, 3):
        rest = [n for n in d20 if n not in c]
        key = frozenset([frozenset(c), frozenset(rest)])
        if key not in {frozenset([frozenset(x), frozenset(y)])
                       for x, y in d20_splits}:
            d20_splits.append((list(c), rest))
    out("20脚分配 %d 种" % len(d20_splits))

    # ---- 16脚：贪心 + 局部搜索 ----
    def split16(seed):
        rnd = random.Random(seed)
        caps = [4, 4, 4, 3]
        best = None
        for _ in range(300):
            order = list(d16)
            rnd.shuffle(order)
            cols = [[] for _ in caps]
            ok = True
            for n in order:
                cands = []
                for i in range(4):
                    if len(cols[i]) < caps[i]:
                        s = sum(wt.get(tuple(sorted((n, o))), 0) for o in cols[i])
                        cands.append((-s, i))
                if not cands:
                    ok = False
                    break
                cands.sort()
                cols[cands[0][1]].append(n)
            if not ok:
                continue
            # 局部搜索
            cur = [list(c) for c in cols]
            cc = cost(cur)
            for _ in range(4000):
                a, b = rnd.sample(range(4), 2)
                if not cur[a] or not cur[b]:
                    continue
                i = rnd.randrange(len(cur[a]))
                j = rnd.randrange(len(cur[b]))
                na = [x for k, x in enumerate(cur[a]) if k != i] + [cur[b][j]]
                nb = [x for k, x in enumerate(cur[b]) if k != j] + [cur[a][i]]
                if len(na) > caps[a] or len(nb) > caps[b]:
                    continue
                t = [list(c) for c in cur]
                t[a] = na
                t[b] = nb
                tc = cost(t)
                if tc <= cc:
                    cur, cc = t, tc
            if best is None or cc < best[0]:
                best = (cc, [list(c) for c in cur])
        return best

    s16 = split16(42)
    if not s16:
        out("!! 16脚无解")
        return 2
    out("16脚分列完成 成本 %d" % s16[0])
    for i, c in enumerate(s16[1]):
        out("  16列%d: %d片 %s" % (i, len(c), ",".join(sorted(c))))

    # ---- 组合最优 ----
    best = None
    for rs in rom_splits:
        for ds in d20_splits:
            cols = [list(rs[0]), list(rs[1]), list(ds[0]), list(ds[1])]
            cols += [list(c) for c in s16[1]]
            # 校验高度
            okc = True
            for c in cols:
                w, h = colstats(c)
                if h > H + 1e-6:
                    okc = False
                    break
            if not okc:
                continue
            c0 = cost(cols)
            if best is None or c0 < best[0]:
                best = (c0, cols)

    if not best:
        out("!! 无可行组合")
        return 2

    c0, cols = best
    # 列顺序优化（重心法）
    def reorder(cols):
        pos = {}
        for i, c in enumerate(cols):
            for n in c:
                pos[n] = i
        nb = collections.defaultdict(list)
        for (x, y), v in wt.items():
            for _ in range(min(v, 8)):
                nb[x].append(y)
                nb[y].append(x)
        sc = []
        for i, c in enumerate(cols):
            s, cnt = 0.0, 0
            for n in c:
                for o in nb[n]:
                    s += pos[o]
                    cnt += 1
            sc.append((s / cnt if cnt else i, i))
        sc.sort()
        return [cols[i] for _, i in sc]

    for _ in range(30):
        cols = reorder(cols)
    c1 = cost(cols)

    out("\n=== 最优分列（成本 %d -> %d）===" % (c0, c1))
    tw = 0
    for i, c in enumerate(cols):
        w, h = colstats(c)
        tw += w
        out("  列%d 宽%6.1f 高%7.1f/%.0f %d片  %s"
            % (i, w, h, H, len(c), ",".join(sorted(c))))
    tw += GAP * (len(cols) - 1)
    out("总宽 %.1f / 可用 %.1f  %s" % (tw, UW, "OK" if tw <= UW + 1e-6 else "FAIL"))

    # ---- 出坐标 ----
    x = EDGE + HDR
    y1 = Hb - EDGE
    placed = []
    for i, c in enumerate(cols):
        cs = sorted(c, key=lambda n: -sum(wt.get(tuple(sorted((n, o))), 0) for o in c))
        y = y1
        for n in cs:
            w, h = dims[n]
            placed.append({"des": n, "rot": 90, "cx": x + w / 2.0,
                           "cy": y - h / 2.0, "w": w, "h": h, "col": i})
            y -= h + GAP
        x += colstats(c)[0] + GAP

    # 零重叠 + 边界
    bad = []
    for i in range(len(placed)):
        A = placed[i]
        ax0, ax1 = A["cx"] - A["w"] / 2, A["cx"] + A["w"] / 2
        ay0, ay1 = A["cy"] - A["h"] / 2, A["cy"] + A["h"] / 2
        for j in range(i + 1, len(placed)):
            B = placed[j]
            bx0, bx1 = B["cx"] - B["w"] / 2, B["cx"] + B["w"] / 2
            by0, by1 = B["cy"] - B["h"] / 2, B["cy"] + B["h"] / 2
            ox = min(ax1, bx1) - max(ax0, bx0)
            oy = min(ay1, by1) - max(ay0, by0)
            if ox > 1e-6 and oy > 1e-6:
                bad.append((A["des"], B["des"], round(ox, 1), round(oy, 1)))

    xmin = min(p["cx"] - p["w"] / 2 for p in placed)
    xmax = max(p["cx"] + p["w"] / 2 for p in placed)
    ymin = min(p["cy"] - p["h"] / 2 for p in placed)
    ymax = max(p["cy"] + p["h"] / 2 for p in placed)
    out("\n=== 验证 ===")
    out("重叠 %d 对" % len(bad))
    for z in bad[:8]:
        out("  %s<->%s x%.1f y%.1f" % z)
    out("占用 x[%.1f,%.1f] y[%.1f,%.1f]  板[0,%.0f]x[0,%.0f]"
        % (xmin, xmax, ymin, ymax, Wb, Hb))
    inside = (xmin >= EDGE - 1e-6 and xmax <= Wb - EDGE + 1e-6
              and ymin >= EDGE - 1e-6 and ymax <= Hb - EDGE + 1e-6)
    out("全部在板内: %s" % inside)

    if not bad and inside:
        json.dump({"placed": placed, "cols": cols, "cost": c1, "gap": GAP},
                  open(".work/B04-2_pack_ok.json", "w", encoding="utf-8",
                       newline="\n"), ensure_ascii=False, indent=1)
        out("\n-> .work/B04-2_pack_ok.json")
    return 0


if __name__ == "__main__":
    sys.exit(main())
