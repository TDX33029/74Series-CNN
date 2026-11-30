# -*- coding: utf-8 -*-
"""Compare one EDA PCB against source layout: uniform delta? rotation/layer mismatch?"""
import json, os, re, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")
WIN = None


def health():
    r = subprocess.run(["easyeda", "health"], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV, timeout=60)
    d = json.JSONDecoder().raw_decode(r.stdout[r.stdout.find("{"):])[0]
    return d["found"]["raw"]["windows"][0]["windowId"]


WIN = health()
gname = sys.argv[1]
bno = int(sys.argv[2])
sp = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))[gname]
key = [k for k in sp["boards"] if re.search(r"-%d(_|$)" % bno, k)][0]
doc = sp["boards"][key]["p"]
subprocess.run(["easyeda", "project", "open", "--window", WIN, "--project-uuid",
                sp["uuid"], "--allow-discard-unsaved", "--skip-version-check"],
               capture_output=True, text=True, encoding="utf-8", errors="replace",
               env=ENV, timeout=900)
lay = json.load(open(os.path.join(AUTH, "%s_pcb_b%d.json" % (gname, bno)), encoding="utf-8"))
r = subprocess.run(["easyeda", "pcb", "list", "--window", WIN, "--doc", doc,
                    "--include-bbox"], capture_output=True, text=True,
                   encoding="utf-8", errors="replace", env=ENV, timeout=300)
d = json.JSONDecoder().raw_decode(r.stdout[r.stdout.find("{"):])[0]
comps = d["result"]["components"]
by = {c["designator"]: c for c in comps}
deltas = []
miss = []
rot = []
layr = []
for p in lay["parts"]:
    c = by.get(p["ref"])
    if not c:
        miss.append(p["ref"]); continue
    b = c["bbox"]
    cx = (b["minX"] + b["maxX"]) / 2
    cy = (b["minY"] + b["maxY"]) / 2
    deltas.append((p["ref"], round(cx - p["x"], 2), round(cy - p["y"], 2)))
    if int(c["rotation"]) % 180 != int(p["rot"]) % 180:
        rot.append((p["ref"], c["rotation"], p["rot"]))
    if int(c["layer"]) != int(p["layer"]):
        layr.append((p["ref"], c["layer"], p["layer"]))
print("comps", len(comps), "parts", len(lay["parts"]), "miss", len(miss))
print("rot mismatch", len(rot), rot[:5])
print("layer mismatch", len(layr), layr[:5])
from collections import Counter
c = Counter((dx, dy) for _, dx, dy in deltas)
print("delta top", c.most_common(5))
print("sample", deltas[:5])
