#!/usr/bin/env python3
"""V3 拆板落地的一键流水线（全部离线，除最后一步 apply）。

阶段划分与每阶段的输入/输出：

  A. 网表           reports/RESPLIT_V3_20261128.json
                    -> split_netlists_v3/<board>.txt            （已存在）

  B. partition      -> partitions/V3_ALL_20261128.json          （已存在）

  C. composition    gen_composition.py（借用原始 IR 的器件几何）
                    -> v3_compositions/<board>.json

  D. 器件身份       patch_device_identity.py（16位 symbol id -> 32位库 UUID）
                    -> v3_compositions_patched/<board>.json

  E. 匿名网改名     rename_anon_nets.py（$xxx -> N_xxx，可标注）
                    -> v3_compositions_named/<board>.json

  F. 布局           relayout_placements.py（按真实 bbox 分行摆放）
                    -> v3_compositions_laid/<board>.json

  G. 引脚补全       fill_missing_pins.py（补 NC 脚、两侧对齐）
                    -> v3_compositions_full/<board>.json

  H. layout-plan 输入  gen_layout_plan.py
                    -> v3_layout_plan/<board>.json

  I. layout-plan    easyeda sch layout-plan（离线 A* 求解）
                    -> v3_layout_plan/<board>.out.json

本脚本按需运行 C..H（幂等，已存在则跳过），然后对每块板跑 I。

用法：
  python -I -m reconcile.run_v3_pipeline              # 全部 44 块
  python -I -m reconcile.run_v3_pipeline --board X    # 单块
  python -I -m reconcile.run_v3_pipeline --stage h    # 只到 H
"""
from __future__ import annotations

import argparse
import glob
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
PLAN = os.path.join(ROOT, "reports", "RESPLIT_V3_20261128.json")


def run(cmd, label):
    print("\n=== %s ===" % label)
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace")
    out = ((r.stdout or "") + (r.stderr or "")).strip()
    if out:
        # 终端是 GBK，不能直接 print 非 GBK 字符（例如进度符号）
        print(out[-1200:].encode("gbk", "replace").decode("gbk"))
    if r.returncode != 0:
        print("!! %s 失败 (exit %d)" % (label, r.returncode))
        return False
    return True


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", default=None)
    ap.add_argument("--stage", default="i", choices=list("abcdefghi"))
    ap.add_argument("--skip-layout-plan", action="store_true")
    a = ap.parse_args()

    stage = a.stage.lower()

    boards = []
    if a.board:
        boards = [a.board]
    else:
        plan = json.load(open(PLAN, encoding="utf-8"))
        boards = [b["name"] for b in plan["finalBoards"]]

    # C
    if stage <= "c":
        for b in boards:
            p = os.path.join(ROOT, "v3_compositions", b + ".json")
            if os.path.isfile(p):
                continue
            run([sys.executable, "-I", "gen_composition.py", "--board", b,
                 "--partition", "partitions/V3_ALL_20261128.json",
                 "--netlist", "split_netlists_v3/%s.txt" % b,
                 "--out", p, "--report",
                 os.path.join(ROOT, "v3_compositions", b + ".report.json")],
                "C composition %s" % b)

    # D
    if stage >= "d":
        run([sys.executable, "-I", "reconcile/patch_device_identity.py"],
            "D device identity")

    # E..H
    if stage >= "e":
        run([sys.executable, "-I", "reconcile/rename_anon_nets.py"], "E rename nets")
    if stage >= "f":
        run([sys.executable, "-I", "reconcile/relayout_placements.py"], "F relayout")
    if stage >= "g":
        run([sys.executable, "-I", "reconcile/fill_missing_pins.py"], "G fill pins")
    if stage >= "h":
        cmd = [sys.executable, "-I", "reconcile/gen_layout_plan.py"]
        if a.board:
            cmd += ["--board", a.board]
        run(cmd, "H layout-plan input")

    # I
    if stage >= "i" and not a.skip_layout_plan:
        for b in boards:
            src = os.path.join(ROOT, "v3_layout_plan", b + ".json")
            dst = os.path.join(ROOT, "v3_layout_plan", b + ".out.json")
            if os.path.isfile(dst) and os.path.getsize(dst) > 0:
                continue
            if not os.path.isfile(src):
                print("!! 缺 %s" % src)
                continue
            print("\n=== I layout-plan %s ===" % b)
            env = dict(os.environ, MSYS_NO_PATHCONV="1")
            r = subprocess.run(
                ["easyeda", "sch", "layout-plan", "--from", src, "--out", dst],
                cwd=ROOT, env=env, capture_output=True, text=True,
                encoding="utf-8", errors="replace")
            msg = ((r.stdout or "") + (r.stderr or "")).strip()
            ok = os.path.isfile(dst) and os.path.getsize(dst) > 0
            print("%-22s %s | %s" % (b, "OK" if ok else "FAIL", msg[-300:]))

    # 汇总
    print("\n" + "=" * 60)
    n_full = len(glob.glob(os.path.join(ROOT, "v3_compositions_full", "*.json")))
    n_lp = len([p for p in glob.glob(os.path.join(ROOT, "v3_layout_plan", "*.out.json"))
                if os.path.getsize(p) > 0])
    print("composition_full: %d / 44" % n_full)
    print("layout_plan 成功: %d / 44" % n_lp)


if __name__ == "__main__":
    main()
