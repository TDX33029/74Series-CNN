#!/usr/bin/env python3
"""整板落地（板框 + 六层 + import + 快速摆放），一步到位。

用法：
  python -I reconcile/land_group_fast.py --group B05 --board 2 --window <id>
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")
W_MIL, H_MIL = 3937.00787, 3228.34646


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def log(s):
    print(s, flush=True)


def cli(args, timeout=600):
    r = subprocess.run(["easyeda"] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV,
                       timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", required=True)
    ap.add_argument("--board", type=int, required=True)
    ap.add_argument("--window", required=True)
    a = ap.parse_args()
    sp = load(os.path.join(AUTH, "split_projects.json"))
    g = next(k for k in sp if k.upper().startswith(a.group.upper()))
    rec = sp[g]["boards"]
    key = next(k for k in rec if k.endswith("-%d_%s" % (a.board, g.split("A_")[1])) or
               k.endswith("-%d" % a.board))
    doc = rec[key]["p"]
    log("%s 板%d pcb=%s" % (g, a.board, doc))

    pts = "[[0,0],[%.3f,0],[%.3f,%.3f],[0,%.3f]]" % (W_MIL, W_MIL, H_MIL, H_MIL)
    rc, out = cli(["pcb", "outline-set", "--window", a.window, "--doc", doc,
                   "--points", pts], 600)
    log("outline rc=%d ok=%s" % (rc, '"ok": true' in out or '"ok":true' in out))
    rc, out = cli(["pcb", "stackup", "set", "--window", a.window, "--doc", doc,
                   "--layers", "6", "--signal", "15", "--signal", "16",
                   "--signal", "17", "--signal", "18"], 600)
    log("stackup rc=%d ok=%s" % (rc, '"ok": true' in out or '"ok":true' in out))

    rc, out = cli(["pcb", "import-changes", "--window", a.window,
                   "--doc", doc], 900)
    i = out.find("{")
    n = None
    if i >= 0:
        try:
            d = json.JSONDecoder().raw_decode(out[i:])[0]
            n = ((d.get("result") or {}).get("componentsAfter")
                 or (d.get("result") or {}).get("total"))
        except Exception:
            pass
    log("import rc=%d componentsAfter=%s" % (rc, n))
    if rc != 0:
        return 1

    rc = subprocess.call([sys.executable, "-I", "-u",
                          os.path.join(HERE, "place_group_fast.py"),
                          "--group", a.group, "--board", str(a.board),
                          "--window", a.window], cwd=ROOT)
    log("place rc=%d" % rc)
    return rc


if __name__ == "__main__":
    sys.exit(main())
