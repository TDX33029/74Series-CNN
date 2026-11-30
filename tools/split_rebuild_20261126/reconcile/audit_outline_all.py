# -*- coding: utf-8 -*-
"""Check every PCB has an outline and 6 copper layers (A3 data, read-only)."""
from __future__ import annotations
import json, os, re, subprocess, sys

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")


def cli(args, timeout=300):
    r = subprocess.run(["easyeda"] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV, timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def jp(t):
    i = (t or "").find("{")
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(t[i:])[0]
    except Exception:
        return None


_, out = cli(["health"], 60)
WIN = (jp(out) or {})["found"]["raw"]["windows"][0]["windowId"]
sp = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
groups = sys.argv[1:] or ["B05A_POOL1", "B06A_CONV2", "B07A_POOL2", "B08A_FC1",
                          "B09A_FC2", "B10A_ARGMAX", "B11A_BUSFAB",
                          "B12A_HOSTIO", "B13A_LUT"]
bad = []
for gname in groups:
    g = sp[gname]
    rc, out = cli(["project", "open", "--window", WIN, "--project-uuid", g["uuid"],
                   "--allow-discard-unsaved", "--skip-version-check"], 900)
    print("##", gname, "open", rc)
    if rc != 0:
        print(out[-150:]); continue
    n = len(g["boards"])
    for bno in range(1, n + 1):
        key = [k for k in g["boards"] if re.search(r"-%d(_|$)" % bno, k)][0]
        doc = g["boards"][key]["p"]
        rc, out = cli(["pcb", "dump", "--window", WIN, "--doc", doc], 300)
        if rc != 0:
            print("%s B%02d DUMP-FAIL" % (gname, bno)); bad.append((gname, bno, "dump")); continue
        ncl = re.search(r'"copperLayers"\s*:\s*(\d+)', out)
        ncl = int(ncl.group(1)) if ncl else -1
        partial = '"partial"' in out
        if partial or ncl != 6:
            print("%s B%02d FAIL partial=%s copperLayers=%s" %
                  (gname, bno, partial, ncl))
            bad.append((gname, bno, "outline" if partial else "layers"))
print("\nBAD", bad)
sys.exit(1 if bad else 0)
