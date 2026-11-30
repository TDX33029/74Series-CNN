# -*- coding: utf-8 -*-
"""Read-only audit: EDA component bbox centers vs source layout.

For each requested group, open its project once, list every board, and report:
  - component count vs expected (parts + conns + ext header)
  - missing / extra designators
  - rotation / layer mismatches
  - bbox-center delta distribution (is the whole board just translated?)
"""
from __future__ import annotations
import json, os, re, subprocess, sys
from collections import Counter

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")


def cli(args, timeout=300):
    r = subprocess.run(["easyeda"] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV, timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def jparse(t):
    i = t.find("{")
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(t[i:])[0]
    except Exception:
        return None


def health_win():
    _, out = cli(["health"], 60)
    d = jparse(out) or {}
    return d["found"]["raw"]["windows"][0]["windowId"]


WIN = health_win()
GROUPS = sys.argv[1:] or ["B09A_FC2", "B10A_ARGMAX", "B11A_BUSFAB",
                          "B12A_HOSTIO", "B13A_LUT"]
sp = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
ext_all = json.load(open(os.path.join(AUTH, "ext_headers.json"), encoding="utf-8"))

for gname in GROUPS:
    g = sp[gname]
    build = json.load(open(os.path.join(AUTH, gname + "_build.json"), encoding="utf-8"))
    ext_by_board = {int(h["board"]): h for h in ext_all["headers"] if h["group"] == gname}
    rc, out = cli(["project", "open", "--window", WIN, "--project-uuid", g["uuid"],
                   "--allow-discard-unsaved", "--skip-version-check"], 900)
    print("\n########", gname, "project open rc=", rc)
    if rc != 0:
        print(out[-200:]); continue
    for bno, bd in enumerate(build["boards"], 1):
        key = [k for k in g["boards"] if re.search(r"-%d(_|$)" % bno, k)][0]
        doc = g["boards"][key]["p"]
        lay = json.load(open(os.path.join(
            AUTH, "%s_pcb_b%d.json" % (gname, bno)), encoding="utf-8"))
        parts = {p["ref"]: p for p in lay["parts"]}
        conns = lay.get("conns") or {}
        want = {r: {"x": p["x"], "y": p["y"], "rot": p["rot"], "layer": p["layer"]}
                for r, p in parts.items()}
        for r, (x, y, l) in conns.items():
            want[r] = {"x": x, "y": y, "rot": 0, "layer": l}
        rc, out = cli(["pcb", "list", "--window", WIN, "--doc", doc,
                       "--include-bbox"], 300)
        d = jparse(out) or {}
        comps = (d.get("result") or {}).get("components") or []
        if not comps:
            print("B%02d doc=%s LIST-FAIL %s" % (bno, doc, out[-80:]))
            continue
        by = {c.get("designator"): c for c in comps}
        miss = [r for r in want if r not in by]
        extra = [r for r in by if r not in want]
        rot = []
        layer = []
        deltas = []
        for r, w in want.items():
            c = by.get(r)
            if not c:
                continue
            bb = c.get("bbox") or {}
            if not bb:
                continue
            cx = (bb["minX"] + bb["maxX"]) / 2.0
            cy = (bb["minY"] + bb["maxY"]) / 2.0
            deltas.append((r, cx - w["x"], cy - w["y"]))
            if int(c.get("rotation") or 0) % 180 != int(w["rot"]) % 180:
                rot.append(r)
            if int(c.get("layer") or 1) != int(w["layer"]):
                layer.append(r)
        c = Counter((round(dx, 1), round(dy, 1)) for _, dx, dy in deltas)
        dom, cnt = (c.most_common(1)[0] if c else ((0, 0), 0))
        offdom = sum(1 for _, dx, dy in deltas
                     if abs(dx - dom[0]) > 0.6 or abs(dy - dom[1]) > 0.6)
        print("B%02d comps=%d want=%d miss=%s extra=%s rot=%d lay=%d "
              "dom=%s(%d/%d) offdom=%d" %
              (bno, len(comps), len(want), miss[:4], extra[:4], len(rot),
               len(layer), dom, cnt, len(deltas), offdom))
        if miss or extra or rot or layer or offdom:
            samples = [(r, round(dx, 1), round(dy, 1)) for r, dx, dy in deltas
                       if abs(dx - dom[0]) > 0.6 or abs(dy - dom[1]) > 0.6][:5]
            if samples:
                print("   offdom sample", samples)
