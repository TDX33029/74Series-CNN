# -*- coding: utf-8 -*-
"""核对 B05-1 下边 L2 与 B05-2 上边 L1 的 30p 焊盘是否镜像对齐。"""
import json, os, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")
WIN = "5802eaed-ce50-4753-8947-0ae313a1afa6"
P = json.load(open(os.path.join(ROOT, ".work", "auth", "split_projects.json"), encoding="utf-8"))


def cli(*a, timeout=300):
    r = subprocess.run(["easyeda", *a], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV, timeout=timeout)
    s = r.stdout
    return r.returncode, s[s.find("{"):] if "{" in s else s


def comps(doc):
    _, s = cli("pcb", "list", "--window", WIN, "--doc", doc, "--include-pads")
    return json.loads(s)["result"]["components"]


g = P["B05A_POOL1"]
cli("project", "open", "--window", WIN, "--project-uuid", g["uuid"],
    "--allow-discard-unsaved", "--skip-version-check")
for bname in ("B05A-1_POOL1", "B05A-2_POOL1"):
    doc = g["boards"][bname]["p"]
    print(f"\n=== {bname} ===")
    for c in comps(doc):
        if c["designator"] not in ("J1", "J2", "J3", "J4"):
            continue
        pads = c.get("pads") or []
        ys = sorted({round(p["y"], 3) for p in pads})
        xs = (min(p["x"] for p in pads), max(p["x"] for p in pads))
        print(c["designator"], "layer", c["layer"], "焊盘行y", ys,
              "x范围", xs, "脚数", len(pads))
        # 每一行取平均值，验证两排是否关于 y=1614.173 对称
        rows = {}
        for p in pads:
            rows.setdefault(round(p["y"], 3), []).append(p["x"])
        for y, xv in sorted(rows.items()):
            print("   row", y, "x", min(xv), "..", max(xv), "n", len(xv))
