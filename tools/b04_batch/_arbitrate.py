#!/usr/bin/env python3
"""主代理裁决实验：对原始board.json生成等价layout，跑同样工具链，
对比原板 vs 规划方案的工具退出码，判定 simulate FAIL 是否板型固有/工具缺陷。"""
import json, os, subprocess, sys

BASE = os.path.dirname(os.path.abspath(__file__))
DATA = os.path.join(BASE, "data")
TOOLS = os.path.join(os.path.dirname(BASE), "layout_tools")
BOARDS = ["B04-1_CONV1","B04-2_CONV1","B04-3_CONV1","B04-4_CONV1","B04-5_CONV1","B04-6_CONV1"]

def run(args):
    return subprocess.run([sys.executable, "-I"] + args, capture_output=True, text=True, encoding="utf-8", errors="replace").returncode

for b in BOARDS:
    board = os.path.join(DATA, b + "_board.json")
    d = json.load(open(board, encoding="utf-8"))
    # 原始等价 layout: 所有 U 保持当前坐标
    base_layout = {}
    for c in d["comps"]:
        if str(c.get("des","")).startswith("U"):
            base_layout[c["des"]] = {"x":c["x"],"y":c["y"],"rot":c.get("rot",0),"layer":c.get("layer",1)}
    wd = os.path.join(BASE, "plans", b, "_arbitrate")
    os.makedirs(wd, exist_ok=True)
    bl_json = os.path.join(wd, "baseline_layout.json")
    dump = os.path.join(wd, "baseline_dump.json")
    json.dump(base_layout, open(bl_json,"w",encoding="utf-8"), ensure_ascii=False)
    # make dump
    run([os.path.join(TOOLS,"make_layout_dump.py"), board, bl_json, dump])
    # check_all_overlap 原板
    rc_cov = run([os.path.join(TOOLS,"check_all_overlap.py"), dump, os.path.join(wd,"baseline_cov.txt")])
    # simulate 原板
    rc_sim = run([os.path.join(TOOLS,"simulate.py"), dump, bl_json,
                  os.path.join(wd,"baseline_sim.md"), os.path.join(wd,"baseline_sim.svg")])
    # 规划方案
    pdump = os.path.join(BASE,"plans",b,"sim_dump.json")
    playout = os.path.join(BASE,"plans",b,"layout.json")
    rc_cov_new = run([os.path.join(TOOLS,"check_all_overlap.py"), pdump])
    rc_sim_new = run([os.path.join(TOOLS,"simulate.py"), pdump, playout,
                      os.path.join(wd,"plan_sim.md"), os.path.join(wd,"plan_sim.svg")])
    print(f"{b}: 原板[check={rc_cov} sim={rc_sim}]  规划[check={rc_cov_new} sim={rc_sim_new}]")
