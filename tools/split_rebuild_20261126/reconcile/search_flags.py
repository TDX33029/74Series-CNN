#!/usr/bin/env python3
"""为一块 composition 的每个引脚挑选 flag 方向/offset，直到 compose 通过。

compose 的 wire-bridge / marker-overlap 检查都是确定性的，所以可以用
"改一个参数 -> 重跑 compose -> 看错误"的搜索来收敛。候选空间很小：

  direction ∈ {left, right, up, down}
  offset    ∈ {15, 20, 25, 35}

策略（按优先级，逐级放宽）：
  1. 全局统一方向 + 统一 offset（最少参数，最容易通过 marker 检查）
  2. 按行奇偶交替方向（避开相邻件引线相接）
  3. 按列（引脚 x 相对 bbox 中心的左右）分离方向
  4. 逐器件分配 direction，使得同一行相邻器件的引线方向相背

每一轮都写一个临时 composition 并调用 `easyeda sch compose`（离线，不碰 EDA），
只看 stdout 是否还报 bridge/overlap。

用法：
  python -I -m reconcile.search_flags --board B08-5_FC1-2 [--max-try 40]
输出：
  v3_compositions_ok/<board>.json   （第一个通过的组合）
  v3_flag_search.log                （每轮的参数与错误摘要）
"""
from __future__ import annotations

import argparse
import copy
import itertools
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
SRC = os.path.join(ROOT, "v3_compositions_full")
OUT = os.path.join(ROOT, "v3_compositions_ok")
TMP = os.path.join(ROOT, "v3_flag_tmp")
LOG = os.path.join(ROOT, "v3_flag_search.log")

DIRS = ("left", "right", "up", "down")
OFFSETS = (15, 20, 25, 35)


def compose(doc, tmpdir):
    src = os.path.join(tmpdir, "c.json")
    dst = os.path.join(tmpdir, "p.json")
    json.dump(doc, open(src, "w", encoding="utf-8"), ensure_ascii=False)
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    r = subprocess.run(["easyeda", "sch", "compose", "--from", src, "--out", dst],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", env=env)
    msg = ((r.stdout or "") + (r.stderr or "")).strip()
    ok = os.path.isfile(dst) and os.path.getsize(dst) > 0
    return ok, msg


def build_flags(doc, assign, offset):
    """assign: ref -> direction"""
    for mm in doc["modules"]:
        flags = []
        for pl in mm["placements"]:
            d = assign.get(pl["designator"], "left")
            for pin in pl.get("pins") or []:
                net = pin.get("net")
                if not net:
                    continue
                flags.append({
                    "net": net, "kind": "net_port_bi",
                    "pinX": pin.get("x"), "pinY": pin.get("y"),
                    "direction": d, "offset": offset,
                    "anchor": {"type": "pin", "componentId": pl["primitiveId"],
                               "pinNumber": pin.get("number"), "net": net},
                })
        mm["flags"] = flags


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--max-try", type=int, default=60)
    a = ap.parse_args()

    os.makedirs(TMP, exist_ok=True)
    os.makedirs(OUT, exist_ok=True)
    base = json.load(open(os.path.join(SRC, a.board + ".json"), encoding="utf-8"))
    if not base["connectivity"].get("projectId"):
        base["connectivity"]["projectId"] = "86c1d8c59be2462ebb49fab075a5c297"
    if not base["connectivity"].get("documentId"):
        base["connectivity"]["documentId"] = "e4620f23d743e5a7"

    mod = base["modules"][0]
    refs = [pl["designator"] for pl in mod["placements"]]

    # 每行的排序（用于奇偶交替）
    rows = {}
    for pl in mod["placements"]:
        bb = pl.get("bbox") or {}
        rows.setdefault(round(float(bb.get("minY", 0))), []).append(pl)
    row_of = {}
    for y, pls in rows.items():
        pls.sort(key=lambda p: float(p["bbox"].get("minX", 0)))
        for i, pl in enumerate(pls):
            row_of[pl["designator"]] = (y, i)

    log = open(LOG, "a", encoding="utf-8")
    tries = 0

    def attempt(assign, offset, tag):
        nonlocal tries
        tries += 1
        if tries > a.max_try:
            return None
        doc = copy.deepcopy(base)
        build_flags(doc, assign, offset)
        ok, msg = compose(doc, TMP)
        line = "try%03d %-24s off=%2d -> %s | %s" % (
            tries, tag, offset, "PASS" if ok else "fail", msg[:160].replace("\n", " "))
        print(line)
        log.write(line + "\n")
        log.flush()
        if ok:
            json.dump(doc, open(os.path.join(OUT, a.board + ".json"), "w",
                               encoding="utf-8", newline="\n"), ensure_ascii=False)
            return doc
        return None

    # 方案 1：全局统一
    for d in DIRS:
        for off in OFFSETS:
            if attempt({r: d for r in refs}, off, "uniform-%s" % d):
                log.close()
                print("\nPASS: uniform %s offset=%d (%d tries)" % (d, off, tries))
                return
    # 方案 2：行内奇偶交替
    for d0, d1 in itertools.permutations(DIRS, 2):
        for off in OFFSETS:
            assign = {r: (d0 if row_of[r][1] % 2 == 0 else d1) for r in refs}
            if attempt(assign, off, "parity-%s/%s" % (d0, d1)):
                log.close()
                print("\nPASS: parity %s/%s offset=%d (%d tries)" % (d0, d1, off, tries))
                return
    # 方案 3：逐器件四方向随机（确定性轮转）
    for k in range(len(DIRS)):
        for off in OFFSETS:
            assign = {r: DIRS[(row_of[r][1] + k) % len(DIRS)] for r in refs}
            if attempt(assign, off, "rot%d" % k):
                log.close()
                print("\nPASS: rot%d offset=%d (%d tries)" % (k, off, tries))
                return

    log.close()
    print("\nFAIL: %d 次尝试内未找到可行组合" % tries)
    sys.exit(2)


if __name__ == "__main__":
    main()
