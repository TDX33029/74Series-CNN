# -*- coding: utf-8 -*-
"""审计每组第一/第二块板的 30p 顶层-底层接缝（只读，不改）。"""
import json, os, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")
WIN = "02f58238-b968-4b05-b274-12b5a1e02dcd"


def cli(*a, timeout=300):
    r = subprocess.run(["easyeda", *a], capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV, timeout=timeout)
    s = r.stdout + r.stderr
    i = s.find("{")
    if i < 0:
        return r.returncode, None, s
    try:
        d, _ = json.JSONDecoder().raw_decode(s[i:])
    except Exception:
        return r.returncode, None, s[-300:]
    return r.returncode, d, ""


P = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
for gname in ["B05A_POOL1", "B06A_CONV2", "B07A_POOL2", "B08A_FC1", "B09A_FC2",
              "B10A_ARGMAX", "B11A_BUSFAB", "B12A_HOSTIO"]:
    g = P[gname]
    rc, d, err = cli("project", "open", "--window", WIN, "--project-uuid", g["uuid"],
                     "--allow-discard-unsaved", "--skip-version-check", timeout=600)
    print(f"\n=== {gname} project_open rc={rc} ===")
    boards = sorted(((int(k.split('-')[1].split('_')[0]), k) for k in g["boards"].keys()))[:2]
    for n, bname in boards:
        doc = g["boards"][bname]["p"]
        rc, d, err = cli("pcb", "list", "--window", WIN, "--doc", doc, "--include-bbox")
        if rc != 0 or not d:
            print(f"  b{n} ERR {err[-120:]}")
            continue
        comps = d.get("result", {}).get("components") or []
        js = {}
        for c in comps:
            if c.get("designator") in ("J1", "J2", "J3", "J4"):
                bb = c.get("bbox") or {}
                js[c["designator"]] = (c["layer"], round((bb.get("minY", 0) + bb.get("maxY", 0)) / 2, 3))
        print(f"  b{n} {bname}: {js}")
