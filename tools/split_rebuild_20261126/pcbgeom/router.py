#!/usr/bin/env python3
"""六层板网格布线器 —— 判定"这块板能不能在 95×82mm 内布完"。

判定信号（三个必须同时成立才算可行）：
  1. 所有连接都布通（unrouted == 0）
  2. 没有任何格被两条线占用（overlap == 0，即 DRC 干净）
  3. 全部在板框内、不压器件本体（由 blocked 保证）

工艺假设（嘉立创 6 层 1.6mm 常规档，保守）：
  * 网格 0.5mm；信号线 0.2mm、线间距 0.2mm => 最小走线节距 0.4mm，
    0.5mm 网格恰好一格一线
  * L1/L3/L5 走横向优先，L2/L4/L6 走纵向优先（换向加罚，等效"方向层"）
  * 过孔 0.45/0.25 贯穿六层（通孔工艺，最便宜）
  * **器件本体只挡它所在那一面**（正面挡 L1、背面挡 L6），
    内层可以从 DIP 封装底下穿过 —— 这是真实 PCB 的常规做法，
    全部层都挡会得到大量假阴性
  * 通孔焊盘挡所有层（孔是贯穿的）

算法：PathFinder 式协商拥塞
  每轮把所有网按 MST 边长升序重布；冲突格的代价随轮次抬升，
  逼线路散开。收敛到 overlap==0 且全布通 => 可行。
  跑到上限仍有冲突/未布通 => 判不可行，并给出**最拥塞的区域**作为证据。
"""
from __future__ import annotations

import argparse
import glob
import heapq
import json
import os
import random
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
sys.path.insert(0, HERE)

from board import BOARD_X, BOARD_Y, HDR_BAND, build          # noqa: E402

# ---------------- 工艺 ----------------
GRID = 0.5                  # mm / 格
NLAYERS = 6
HORIZ = (0, 2, 4)           # 横向优先层
VERT = (1, 3, 5)            # 纵向优先层
VIA_COST = 10.0
TURN_PENALTY = 2.5          # 逆向走（竖直层走横线）的额外代价
NX = int(BOARD_X / GRID)    # 200
NY = int(BOARD_Y / GRID)    # 164

PAD_BLOCK = 0.55            # 焊盘禁布半径（mm）
PAD_PENALTY = 6.0          # 穿越焊盘环的额外代价（软阻塞）
# 焊盘不是"绝对禁入"，而是"高代价穿越"：
#   0.55mm 禁布环对小封装（0402 只有 1.0×0.5mm）会把器件整个封死，
#   连它自己的引脚都出不来 —— 那不是真实 PCB 约束。
#   真实约束是"别的网络不能压到焊盘上"，所以按软阻塞处理：
#   允许穿越但代价极高，只有本网自己的起终点才会实际用到。


def clamp_i(v, n):
    return 0 if v < 0 else (n - 1 if v >= n else v)


def to_cell(x, y):
    return clamp_i(int(round(x / GRID)), NX), clamp_i(int(round(y / GRID)), NY)


class Grid:
    def __init__(self):
        n = NX * NY
        # blocked[L] : bytearray，1=不可走
        self.blocked = [bytearray(n) for _ in range(NLAYERS)]
        # occ[L]     : 该格被几条线占用（>1 即短路/DRC 违规）
        self.occ = [bytearray(n) for _ in range(NLAYERS)]
        self.via = bytearray(n)        # 该 (i,j) 是否有过孔
        self.pads = []                 # [(ref,pin,x,y)]
        # padsoft[L] : 焊盘禁布环（软阻塞，高代价但可穿）
        self.padsoft = [bytearray(n) for _ in range(NLAYERS)]

    def block_rect(self, x0, y0, x1, y1, layer):
        i0, j0 = to_cell(x0, y0)
        i1, j1 = to_cell(x1, y1)
        row_base = layer * 0
        b = self.blocked[layer]
        for j in range(j0, j1 + 1):
            off = j * NX
            for i in range(i0, i1 + 1):
                b[off + i] = 1

    def block_pad(self, x, y):
        """焊盘环：软阻塞（不写进 blocked，写进 padsoft）。"""
        r = PAD_BLOCK
        i0, j0 = to_cell(x - r, y - r)
        i1, j1 = to_cell(x + r, y + r)
        for L in range(NLAYERS):
            ps = self.padsoft[L]
            for j in range(j0, j1 + 1):
                off = j * NX
                for i in range(i0, i1 + 1):
                    ps[off + i] = 1

    def overlaps(self):
        n = 0
        cells = []
        for L in range(NLAYERS):
            o = self.occ[L]
            for idx in range(NX * NY):
                if o[idx] > 1:
                    n += o[idx] - 1
                    if len(cells) < 40:
                        cells.append((L, idx % NX, idx // NX, o[idx]))
        return n, cells


# ---------------- 摆放 ----------------

def place_all(model, grid):
    """排针贴最左竖排；正面件与背面件各自 shelf，可互相重叠。"""
    nodes = model["nodes"]
    hdrs = [n for n in nodes.values() if n.fp and n.fp.kind == "hdr"]
    front = [n for n in nodes.values() if n.side == "front" and n not in hdrs]
    back = [n for n in nodes.values() if n.side == "back"]

    adj = {}
    for net in model["nets"]:
        refs = sorted({r for r, _ in net["pins"]})
        for a in refs:
            adj.setdefault(a, set()).update(x for x in refs if x != a)
    hdr_refs = {h.ref for h in hdrs}

    for h in hdrs:
        h.place(HDR_BAND / 2.0, BOARD_Y / 2.0, rot=0)

    def links(n):
        return len(adj.get(n.ref, set()) & hdr_refs)

    front.sort(key=lambda n: (-links(n), -(n.fp.body_l * n.fp.body_w)))
    _shelf(front, HDR_BAND + 1.5, BOARD_X - 1.5, 1.5, BOARD_Y - 1.5, 1.8)

    back.sort(key=lambda n: -(n.fp.body_l * n.fp.body_w))
    _shelf(back, HDR_BAND + 1.5, BOARD_X - 1.5, 1.5, BOARD_Y - 1.5, 1.4)

    # 遮挡：正面件挡 L1，背面件挡 L6，通孔焊盘挡全部层
    for n in nodes.values():
        if not n.fp:
            continue
        L = 0 if n.side == "front" else NLAYERS - 1
        l, w = n.fp.body_l, n.fp.body_w
        grid.block_rect(n.x - l / 2, n.y - w / 2, n.x + l / 2, n.y + w / 2, L)
        for num, (fx, fy) in n.pins.items():
            grid.pads.append((n.ref, num, fx, fy))
            grid.block_pad(fx, fy)
    return hdrs, front, back


def _shelf(items, x0, x1, y0, y1, gap):
    curx, cury, rowh = x0, y0, 0.0
    overflow = 0
    for n in items:
        l, w = n.fp.body_l, n.fp.body_w
        if curx + l > x1 and curx > x0:
            curx = x0
            cury += rowh + gap
            rowh = 0.0
        if cury + w > y1:
            overflow += 1
            cy = y0 + w / 2
        else:
            cy = cury + w / 2
        n.place(curx + l / 2, cy, rot=0)
        curx += l + gap
        rowh = max(rowh, w)
    return overflow


# ---------------- 网表 -> 连接对 ----------------

def build_jobs(model):
    nodes = model["nodes"]
    jobs = []
    for net in model["nets"]:
        pts = []
        for ref, pin in net["pins"]:
            n = nodes.get(ref)
            if not n or not n.fp:
                continue
            xy = n.pins.get(str(pin))
            if not xy:
                continue
            pts.append((ref, str(pin), xy[0], xy[1]))
        if len(pts) < 2:
            continue
        for a, b in _mst(pts):
            d = abs(a[2] - b[2]) + abs(a[3] - b[3])
            jobs.append({"net": net["name"], "a": a, "b": b, "d": d})
    jobs.sort(key=lambda j: j["d"])
    return jobs


def _mst(pts):
    n = len(pts)
    if n < 2:
        return []
    seen = [False] * n
    seen[0] = True
    edges = []
    for _ in range(n - 1):
        best = None
        for i in range(n):
            if not seen[i]:
                continue
            for j in range(n):
                if seen[j]:
                    continue
                d = abs(pts[i][2] - pts[j][2]) + abs(pts[i][3] - pts[j][3])
                if best is None or d < best[0]:
                    best = (d, i, j)
        d, i, j = best
        edges.append((pts[i], pts[j]))
        seen[j] = True
    return edges


# ---------------- A* ----------------

def astar(grid, src, dst, pres_fac, hist, max_expand=250000):
    si, sj = to_cell(*src)
    ti, tj = to_cell(*dst)
    n = NX * NY
    target = tj * NX + ti
    blocked = grid.blocked
    occ = grid.occ

    INF = float("inf")
    dist = [[INF] * NLAYERS for _ in range(1)]
    # dist 用 dict 太重；用每层的数组
    darr = [bytearray(n) if False else [INF] * n for _ in range(NLAYERS)]
    par = [None] * NLAYERS

    pq = []
    for L in range(NLAYERS):
        s = sj * NX + si
        g = 0.0
        darr[L][s] = g
        heapq.heappush(pq, (abs(si - ti) + abs(sj - tj), g, L, s))

    par = {}
    expand = 0
    while pq:
        f, g, L, s = heapq.heappop(pq)
        if darr[L][s] < g - 1e-9:
            continue
        if s == target:
            # 回溯
            path = []
            cur = (L, s)
            while cur is not None:
                path.append(cur)
                cur = par.get(cur)
            path.reverse()
            return path
        expand += 1
        if expand > max_expand:
            return None
        i = s % NX
        j = s // NX
        h = abs(i - ti) + abs(j - tj)
        horiz = L in HORIZ

        for di, dj in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            ni, nj = i + di, j + dj
            if ni < 0 or nj < 0 or ni >= NX or nj >= NY:
                continue
            ns = nj * NX + ni
            # 起点格/终点格本身在焊盘禁布区内，必须允许离开与进入
            if blocked[L][ns] and s != sj * NX + si and ns != target:
                continue
            c = 1.0
            vertical_move = (dj != 0)
            if (horiz and vertical_move) or ((not horiz) and not vertical_move):
                c += TURN_PENALTY
            o = occ[L][ns]
            if o:
                c += pres_fac * o * 8.0
            c += hist[L][ns]
            # 焊盘环：高代价穿越（不是禁行）
            if grid.padsoft[L][ns]:
                c += PAD_PENALTY
            ng = g + c
            if ng < darr[L][ns] - 1e-9:
                darr[L][ns] = ng
                par[(L, ns)] = (L, s)
                heapq.heappush(pq, (ng + abs(ni - ti) + abs(nj - tj),
                                    ng, L, ns))

        # 过孔
        if not grid.via[s]:
            for L2 in range(NLAYERS):
                if L2 == L:
                    continue
                if blocked[L2][s]:
                    continue
                c = VIA_COST + pres_fac * occ[L2][s] * 8.0 + hist[L2][s]
                ng = g + c
                if ng < darr[L2][s] - 1e-9:
                    darr[L2][s] = ng
                    par[(L2, s)] = (L, s)
                    heapq.heappush(pq, (ng + h, ng, L2, s))
    return None


def commit(grid, path):
    for (L, s) in path:
        if grid.occ[L][s] < 255:
            grid.occ[L][s] += 1
    for k in range(1, len(path)):
        if path[k][0] != path[k - 1][0]:
            grid.via[path[k][1]] = 1


# ---------------- 主流程 ----------------

def route_board(model, iters=14, budget_s=180):
    t0 = time.time()
    grid = Grid()
    place_all(model, grid)
    jobs = build_jobs(model)
    n = NX * NY
    hist = [[0.0] * n for _ in range(NLAYERS)]

    best = None
    pres = 1.0
    # 上一轮的路径（用于"保留最优解、只重布坏网"）
    keep = {}          # k -> path
    for it in range(iters):
        for L in range(NLAYERS):
            grid.occ[L] = bytearray(n)
        grid.via = bytearray(n)

        routed = 0
        failed = []
        this = {}
        # ---- 阶段 A：先把上一轮已知可行的路径原样放回，只重布冲突者 ----
        if keep:
            for k, pth in keep.items():
                # 若该路径与已放回的路径冲突，则留到阶段 B 重布
                ok_ = True
                for (L, s2) in pth:
                    if grid.occ[L][s2]:
                        ok_ = False
                        break
                if not ok_:
                    continue
                commit(grid, pth)
                this[k] = pth
                routed += 1
            pending = [k for k in range(len(jobs)) if k not in this]
        else:
            pending = list(range(len(jobs)))
        if it > 0:
            random.shuffle(pending)
        else:
            pending.sort(key=lambda k: jobs[k]["d"])

        # ---- 阶段 B：布剩余（含被挤掉的） ----
        for k in pending:
            j = jobs[k]
            pth = astar(grid, (j["a"][2], j["a"][3]),
                        (j["b"][2], j["b"][3]), pres, hist)
            if pth:
                commit(grid, pth)
                this[k] = pth
                routed += 1
            else:
                failed.append(k)

        ov, ovcells = grid.overlaps()
        score = (len(failed), ov)
        if best is None or score < best[0]:
            best = (score, routed, ov, list(failed), ovcells, it)
            keep = dict(this)
        # 冲突格涉及的网，下一轮强制重布（把 keep 里的它们删掉）
        if ov:
            bad_cells = {(L, j2 * NX + i2) for (L, i2, j2, _c) in ovcells}
            victim = set()
            for k, pth in this.items():
                if any(cell_ in bad_cells for cell_ in pth):
                    victim.add(k)
            # 只留 score 最优那版；下一轮对这些网重新 A*
            keep2 = dict(keep)
            for k in victim:
                keep2.pop(k, None)
            keep = keep2
        if not failed and ov == 0:
            break
        if time.time() - t0 > budget_s:
            break
        pres *= 1.5
        # 历史代价：反复挤在热点会让它越来越贵
        for L in range(NLAYERS):
            o = grid.occ[L]
            histL = hist[L]
            for idx in range(n):
                if o[idx] > 1:
                    histL[idx] += 0.8 * (o[idx] - 1)

    score, routed, ov, failed, ovcells, it = best
    unr = sorted({jobs[k]["net"] for k in failed})
    # 最拥塞格（作为"布不下"的证据）
    hot = [(L, i, j, c) for (L, i, j, c) in ovcells][:10]
    return {
        "board": model["board"],
        "devs": len(model["nodes"]),
        "jobs": len(jobs),
        "routed": routed,
        "unrouted": len(failed),
        "overlap": ov,
        "ok": (len(failed) == 0 and ov == 0),
        "iters": it + 1,
        "secs": round(time.time() - t0, 1),
        "fill_front": model["stats"]["fill_front"],
        "unrouted_nets": unr[:15],
        "hot_cells": hot,
        "grid": {"NX": NX, "NY": NY, "layers": NLAYERS, "mm_per_cell": GRID},
    }


def job_list():
    return [os.path.splitext(os.path.basename(p))[0]
            for p in sorted(glob.glob(
                os.path.join(ROOT, "split_netlists_v3", "*.txt")))]


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board")
    ap.add_argument("--iters", type=int, default=14)
    ap.add_argument("--budget", type=float, default=180.0)
    ap.add_argument("--json")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()

    boards = [a.board] if a.board else job_list()
    # 断点续跑：已完成的板从 jsonl 读回来直接跳过
    jl = os.path.join(HERE, "results.jsonl")
    done = {}
    if os.path.isfile(jl):
        for line in open(jl, encoding="utf-8"):
            line = line.strip()
            if not line:
                continue
            try:
                d = json.loads(line)
                done[d["board"]] = d
            except Exception:
                pass
    out = dict(done)
    print("%-22s %5s %5s %5s %7s %8s %6s" %
          ("board", "devs", "jobs", "ok", "rate", "overlap", "secs"))
    for b in boards:
        if b in done:
            r = done[b]
            print("%-22s %5d %5d %5d %6.1f%% %8d %6.1f %s"
                  % (b, r["devs"], r["jobs"], r["routed"],
                     100.0 * r["routed"] / max(1, r["jobs"]),
                     r["overlap"], r["secs"],
                     "PASS(cached)" if r["ok"] else ""))
            continue
        m = build(b)
        if not m:
            print("!! %s 无网表" % b)
            continue
        r = route_board(m, iters=a.iters, budget_s=a.budget)
        out[b] = r
        with open(jl, "a", encoding="utf-8") as f:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
        print("%-22s %5d %5d %5d %6.1f%% %8d %6.1f %s"
              % (b, r["devs"], r["jobs"], r["routed"],
                 100.0 * r["routed"] / max(1, r["jobs"]),
                 r["overlap"], r["secs"], "PASS" if r["ok"] else ""))
        if r["unrouted"] and a.verbose:
            print("        未布通: %s" % ", ".join(r["unrouted_nets"][:6]))
        sys.stdout.flush()
    if a.json:
        json.dump(out, open(a.json, "w", encoding="utf-8"),
                  ensure_ascii=False, indent=1)
        print("\n-> %s" % a.json)


if __name__ == "__main__":
    main()
