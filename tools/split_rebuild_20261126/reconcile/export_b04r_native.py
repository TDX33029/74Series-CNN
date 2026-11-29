#!/usr/bin/env python3
"""逐板 reload + 导出原生网表（getNetlist 必须 reload 后才新鲜）。"""
import json
import os
import subprocess
import sys

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import br

AUTH = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), ".work", "auth")
PROJ = "f915e75a7ef6476a9362d994bfcd2727"
WIN = os.environ["EDA_WINDOW_ID"]
PGS = {
    2: "470f80ccceba9f50", 3: "d61c702982db5523", 4: "ed4c4faa9a318755",
    5: "1038b2d82a2ffc6a", 6: "5ea7881881e242aa", 7: "363a34c951be3aef",
    8: "fc22c99dc15f1243", 9: "89a18c9878ba580a", 10: "045cf2d8aa46362b",
    11: "c22915c7b7936e03",
}

for bno in sorted(PGS):
    pg = PGS[bno]
    sw = subprocess.run(["easyeda", "doc", "switch", pg, "--project", PROJ],
                         capture_output=True, text=True,
                        encoding="utf-8", errors="replace", timeout=180)
    print("switch b%d rc=%s %s" % (bno, sw.returncode, (sw.stdout or "").strip()[:120]), flush=True)
    if sw.returncode != 0:
        continue
    s = br.ex("return await eda.sch_Netlist.getNetlist();", attempts=3, timeout=240)
    p = os.path.join(AUTH, "b%d_native_netlist.json" % bno)
    open(p, "w", encoding="utf-8").write(s)
    n = json.loads(s)
    print("  native b%d comps=%d bytes=%d" % (bno, len(n["components"]), len(s)), flush=True)
print("DONE")
