# -*- coding: utf-8 -*-
"""只读审计：52 块 EDA PCB 是否有当前源布局的器件与坐标（K42）。"""
import json, os, subprocess, sys
sys.stdout.reconfigure(encoding="utf-8")
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")


def cli(*a, timeout=600):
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


def ctr(c):
    b = c.get("bbox") or {}
    if not b:
        return None
    return ((b["minX"] + b["maxX"]) / 2, (b["minY"] + b["maxY"]) / 2)


P = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
win = None
for gname in sorted(P):
    if not gname.startswith(("B05", "B06", "B07", "B08", "B09", "B10", "B11", "B12", "B13")):
        continue
    g = P[gname]
    if win is None:
        rc, d, _ = cli("health", timeout=120)
        win = ((d or {}).get("found", {}).get("raw", {}).get("windows", [{}])[0].get("windowId"))
    rc, d, err = cli("project", "open", "--window", win, "--project-uuid", g["uuid"],
                     "--allow-discard-unsaved", "--skip-version-check", timeout=900)
    if rc != 0:
        print(gname, "OPEN_FAIL", err[-100:]); continue
    build = json.load(open(os.path.join(AUTH, gname + "_build.json"), encoding="utf-8"))
    print("\n==", gname)
    for bd in build["boards"]:
        n = bd["board"]
        key = next((k for k in g["boards"] if k.endswith("-%d_%s" % (n, gname.split("_", 1)[1]))), None)
        if key is None:
            key = [k for k in g["boards"] if k.endswith("-%d" % n)][0]
        doc = g["boards"][key]["p"]
        lp = os.path.join(AUTH, "%s_pcb_b%d.json" % (gname, n))
        if not os.path.exists(lp):
            print(" b%-2d NO_SRC" % n); continue
        lay = json.load(open(lp, encoding="utf-8"))
        parts = {p["ref"]: p for p in lay["parts"]}
        want = [x["ref"] for x in bd["front"] + bd["back"]]
        want += list((lay.get("conns") or {}).keys())
        want += [x["ref"] for x in bd.get("ext_conns", []) if x["ref"] in parts]
        rc, d, err = cli("pcb", "list", "--window", win, "--doc", doc, "--include-bbox")
        if rc != 0 or not d:
            print(" b%-2d LIST_FAIL %s" % (n, err[-80:])); continue
        comps = d.get("result", {}).get("components") or []
        byref = {c.get("designator"): c for c in comps}
        miss = [r for r in want if r not in byref]
        extra = [r for r in byref if r not in want]
        drift = []
        for r in want:
            c = byref.get(r)
            if not c or r not in parts:
                continue
            p = parts[r]
            cc = ctr(c)
            if cc is None:
                drift.append((r, "NO_BBOX")); continue
            # 连接器 bbox 中心目标含层间修正；审计先跳过连接器坐标，只验存在与层。
            if r in ("J1", "J2", "J3", "J4"):
                if int(c.get("layer") or 0) != int(p.get("layer") or 0):
                    drift.append((r, "LAYER"))
                continue
            dx = cc[0] - p["x"]; dy = cc[1] - p["y"]
            if abs(dx) > 2 or abs(dy) > 2:
                drift.append((r, round(dx, 1), round(dy, 1)))
        print(" b%-2d n=%-3d want=%-3d miss=%-2d extra=%-2d drift=%-3d %s%s%s"
              % (n, len(comps), len(want), len(miss), len(extra), len(drift),
                 (" miss:" + ",".join(miss[:4])) if miss else "",
                 (" extra:" + ",".join(extra[:4])) if extra else "",
                 (" drift:" + str(drift[:3])) if drift else ""))
