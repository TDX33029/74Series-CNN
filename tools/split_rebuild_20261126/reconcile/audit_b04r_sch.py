#!/usr/bin/env python3
"""审计 B04R 每块板原理图页的器件集合与 build 是否一致。"""
import json
import os
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

AUTH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".work", "auth")
PROJ = "f915e75a7ef6476a9362d994bfcd2727"
PGS = {
    1: "f453151adec1ecb0", 2: "470f80ccceba9f50", 3: "d61c702982db5523",
    4: "ed4c4faa9a318755", 5: "1038b2d82a2ffc6a", 6: "5ea7881881e242aa",
    7: "363a34c951be3aef", 8: "fc22c99dc15f1243", 9: "89a18c9878ba580a",
    10: "045cf2d8aa46362b", 11: "c22915c7b7936e03",
}
build = json.load(open(os.path.join(AUTH, "B04R_build.json"), encoding="utf-8"))
for bno, pg in PGS.items():
    r = subprocess.run(["easyeda", "sch", "list", "--doc", pg, "--project", PROJ],
                       capture_output=True, text=True, encoding="utf-8",
                       errors="replace", timeout=180)
    try:
        d = json.loads(r.stdout[r.stdout.find("{"):])
        comps = d["result"]["components"]
    except Exception:
        print("board", bno, "LIST FAIL", r.stdout[-100:], r.stderr[-100:])
        continue
    got = {c.get("designator") for c in comps if c.get("designator")}
    bd = build["boards"][bno - 1]
    want = {x["ref"] for x in bd["front"] + bd["back"]} | {"J1"}
    miss = sorted(want - got)
    extra = sorted(got - want)
    print("board %d  got=%d want=%d  miss=%d %s  extra=%d %s"
          % (bno, len(got), len(want), len(miss), miss[:8], len(extra), extra[:8]))
