#!/usr/bin/env python3
"""把 pcb_layout3 算出的坐标 + 层信息写进 PCB。

pcb_bN.json 的每个器件含：ref / x / y / w / h / rot / layer(1=top,2=bottom)
坐标已是 PCB 坐标系（mil，y 向上，板框左下角为原点）。

用法：
  python -I reconcile/pcb_apply.py --board 1 --window <id> --dry-run
  python -I reconcile/pcb_apply.py --board 1 --window <id>
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")


def cli(args, timeout=600):
    r = subprocess.run(["easyeda"] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV, timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def parse_json(t):
    i = t.find("{")
    if i < 0:
        return None
    depth = 0
    for j in range(i, len(t)):
        if t[j] == "{":
            depth += 1
        elif t[j] == "}":
            depth -= 1
            if depth == 0:
                try:
                    return json.loads(t[i:j + 1])
                except Exception:
                    return None
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, required=True)
    ap.add_argument("--window", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    boards = json.load(open(os.path.join(AUTH, "b04a_boards.json"), encoding="utf-8"))
    pcb = boards["B04A-%d_CONV1" % a.board]["p"]
    lay = json.load(open(os.path.join(AUTH, "pcb_b%d.json" % a.board),
                         encoding="utf-8"))
    parts = lay["parts"]

    rc, out = cli(["pcb", "list", "--window", a.window, "--doc", pcb])
    d = parse_json(out)
    comps = (d or {}).get("result", {}).get("components") or []
    byref = {c["designator"]: c for c in comps}
    print("板%d  PCB %d 件，待摆 %d 件" % (a.board, len(comps), len(parts)))

    miss = [p["ref"] for p in parts if p["ref"] not in byref]
    if miss:
        print("  !! PCB 上缺: %s" % miss[:10])

    ok = fail = 0
    for p in parts:
        c = byref.get(p["ref"])
        if not c:
            fail += 1
            continue
        pid = c["primitiveId"]
        x, y, rot, layer = p["x"], p["y"], p["rot"], p["layer"]
        if a.dry_run:
            print("  %-8s (%5d,%5d) rot=%-3d layer=%d" % (p["ref"], x, y, rot, layer))
            ok += 1
            continue
        # 先层 + 旋转（一次 patch），再 --center 定位置
        patch = {}
        if int(c.get("rotation") or 0) % 180 != rot % 180:
            patch["rotation"] = rot
        if int(c.get("layer") or 1) != layer:
            patch["layer"] = layer
        if patch:
            rc1, o1 = cli(["pcb", "modify", "--window", a.window, "--doc", pcb,
                           "--id", pid, "--patch", json.dumps(patch)], timeout=180)
            if rc1 != 0:
                print("  !! %s patch 失败 %s" % (p["ref"], o1[-120:]))
                fail += 1
                continue
        rc2, o2 = cli(["pcb", "modify", "--window", a.window, "--doc", pcb,
                       "--id", pid, "--center", "--x", str(x), "--y", str(y)],
                      timeout=180)
        if rc2 == 0:
            ok += 1
        else:
            fail += 1
            print("  !! %s 定位失败 %s" % (p["ref"], o2[-120:]))

    print()
    print("摆放 %d 成功 / %d 失败%s" % (ok, fail, "（dry-run）" if a.dry_run else ""))
    return 0 if fail == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
