#!/usr/bin/env python3
"""把一块 PCB 的器件坐标回滚到某个 dump 记录的状态。

用途：某个布局被证明有缺陷（例如跨层焊盘短路）时，用它把板子退回
应用前的实测状态。

坐标口径：dump 里的 bbox 是**实测渲染范围**，这里取 bbox 中心作为目标，
用 `--center` 写入（--center 的语义正是"期望的 bbox 中心"），所以回滚
是精确的、与 anchor 偏移无关。

用法：
  python -I reconcile/pcb_restore.py --dump <dump.json> --window <id> --doc <pcbUuid> [--dry-run]
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")


def cli(args, timeout=180):
    r = subprocess.run(["easyeda"] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV, timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def targets_from_dump(path):
    d = json.load(open(path, encoding="utf-8"))
    out = []
    for c in d["comps"]:
        bb = c["bbox"]
        out.append({
            "ref": str(c["des"]),
            "x": round((bb["minX"] + bb["maxX"]) / 2.0, 3),
            "y": round((bb["minY"] + bb["maxY"]) / 2.0, 3),
            "layer": int(c.get("layer") or 1),
            "rot": int(c.get("rot") or 0),
            "w": round(bb["maxX"] - bb["minX"], 2),
            "h": round(bb["maxY"] - bb["minY"], 2),
        })
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--dump", required=True)
    ap.add_argument("--window", required=True)
    ap.add_argument("--doc", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    parts = targets_from_dump(a.dump)
    print("回滚目标 %d 件" % len(parts))

    rc, out = cli(["pcb", "list", "--window", a.window, "--doc", a.doc, "--include-bbox"])
    i = out.find("{")
    d = json.JSONDecoder().raw_decode(out[i:])[0] if i >= 0 else {}
    comps = (d.get("result") or {}).get("components") or []
    byref = {c["designator"]: c for c in comps}
    print("PCB 现有 %d 件" % len(comps))

    ok = fail = skip = 0
    for p in parts:
        c = byref.get(p["ref"])
        if not c:
            print("  !! PCB 无 %s" % p["ref"])
            fail += 1
            continue
        if a.dry_run:
            ok += 1
            continue
        pid = c["primitiveId"]
        # 层/旋转不同时改：--center 拒绝和 rotation 同批。先 patch，再 center。
        patch = {}
        if int(c.get("layer") or 1) != p["layer"]:
            patch["layer"] = p["layer"]
        if int(c.get("rotation") or 0) % 180 != p["rot"] % 180:
            patch["rotation"] = p["rot"]
        if patch:
            rc1, o1 = cli(["pcb", "modify", "--window", a.window, "--doc", a.doc,
                           "--id", pid, "--patch", json.dumps(patch)])
            if rc1 != 0:
                print("  !! %s patch 失败 %s" % (p["ref"], o1[-140:]))
                fail += 1
                continue
        rc2, o2 = cli(["pcb", "modify", "--window", a.window, "--doc", a.doc,
                       "--id", pid, "--center",
                       "--x", str(p["x"]), "--y", str(p["y"])])
        if rc2 == 0:
            ok += 1
        else:
            print("  !! %s 定位失败 %s" % (p["ref"], o2[-140:]))
            fail += 1

    print("\n回滚 %d 成功 / %d 失败%s"
          % (ok, fail, "（dry-run）" if a.dry_run else ""))
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
