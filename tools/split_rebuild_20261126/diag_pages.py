"""Diagnose logic pages of built split boards (read-only)."""
from __future__ import annotations

import glob
import json
import subprocess
import sys

PROJ = "74CNN-BRD"


def run(args):
    r = subprocess.run(args, capture_output=True, timeout=120)
    out = r.stdout.decode("utf-8", errors="replace")
    try:
        return json.loads(out[out.index("{"):out.rindex("}") + 1])
    except Exception:
        return None


def window():
    d = run(["easyeda", "health"])
    for w in (d or {}).get("found", {}).get("raw", {}).get("windows", []):
        if (w.get("context") or {}).get("projectName") == PROJ:
            return w["windowId"]
    return None


w = window()
print("window", w)
bs = ((run(["easyeda", "board", "list", "--project", PROJ, "--window", w]) or {})
      .get("result") or {}).get("boards") or []
print("boards", len(bs))
ps = ((run(["easyeda", "sch", "pages", "--project", PROJ, "--window", w]) or {})
      .get("result") or {}).get("pages") or []
print("pages", len(ps))

names = sys.argv[1:] or [
    "B06-4B_CONV2", "B06-7B_CONV2", "B08-6A_FC1", "B09-2A_FC2",
    "B09-6B_FC2", "B10-1B_ARGMAX", "B10-2B_ARGMAX", "B04-2C_CONV1",
]
for name in names:
    rp = "tools/split_rebuild_20261126/plans/%s/sch_build_result.json" % name
    rd = json.load(open(rp, encoding="utf-8"))
    nb = rd.get("newBoardName")
    target = [b for b in bs if b.get("name") == nb]
    if not target:
        print(name, "COPIED BOARD MISSING:", nb)
        continue
    su = target[0].get("schematicUuid")
    sub = [p for p in ps if p.get("parentSchematicUuid") == su]
    print("\n", name, "->", nb, "pages", [(p.get("uuid"), p.get("name")) for p in sub])
    for p in sub:
        d = run(["easyeda", "sch", "list", "--page", p.get("uuid"),
                 "--include-pins", "--window", w, "--project", PROJ])
        cs = ((d or {}).get("result") or {}).get("components") or []
        print("   ", p.get("name"), "components", len(cs),
              [c.get("designator") for c in cs[:6]])
