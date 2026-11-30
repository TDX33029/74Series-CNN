# -*- coding: utf-8 -*-
"""Fast final landing: group components by identical bbox-center delta.

Instead of one `pcb modify --center` per component (12-20 s each), refs that
share the same translation are moved in ONE `pcb move --ids ... --dx/--dy`
call.  Components already at target are skipped.  Rotation/layer mismatches
still need per-part patch+center (order: patch first, then center).
"""
from __future__ import annotations
import argparse, json, os, re, subprocess, sys
from collections import defaultdict

sys.stdout.reconfigure(encoding="utf-8")
HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")


def cli(args, timeout=600):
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


def log(s):
    print(s, flush=True)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def health_win():
    _, out = cli(["health"], 60)
    d = jp(out) or {}
    return d["found"]["raw"]["windows"][0]["windowId"]


WIN = health_win()
if not WIN:
    raise SystemExit("EDA windowId 取不到，停止")


def pcb_list(doc):
    rc, out = cli(["pcb", "list", "--window", WIN, "--doc", doc,
                   "--include-bbox"], 300)
    d = jp(out) or {}
    return (d.get("result") or {}).get("components") or [], out


def ctr(c):
    b = c.get("bbox") or {}
    if not b:
        return None
    return ((b["minX"] + b["maxX"]) / 2.0, (b["minY"] + b["maxY"]) / 2.0)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", required=True)
    ap.add_argument("--board", type=int, default=0)
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()
    sp = load(os.path.join(AUTH, "split_projects.json"))
    gname = next((k for k in sp if k.upper().startswith(a.group.upper())), None)
    g = sp[gname]
    build = load(os.path.join(AUTH, gname + "_build.json"))
    ext = load(os.path.join(AUTH, "ext_headers.json"))
    ext_by_board = {int(h["board"]): h for h in ext["headers"] if h["group"] == gname}
    n = len(build["boards"])
    bnos = range(1, n + 1) if (a.all or a.board == 0) else [a.board]

    rc, out = cli(["project", "open", "--window", WIN, "--project-uuid", g["uuid"],
                   "--allow-discard-unsaved", "--skip-version-check"], 900)
    if rc != 0:
        log("工程打开失败: " + out[-200:]); return 2
    log("工程 %s 前台 window=%s" % (gname, WIN))

    results = []
    for bno in bnos:
        bd = build["boards"][bno - 1]
        lay = load(os.path.join(AUTH, "%s_pcb_b%d.json" % (gname, bno)))
        parts = {p["ref"]: dict(p) for p in lay["parts"]}
        conns = lay.get("conns") or {}
        for r, (x, y, l) in conns.items():
            parts.setdefault(r, {"ref": r, "x": x, "y": y, "rot": 0,
                                 "layer": l, "kind": "CONN"})
        want = {}
        for p in bd["front"] + bd["back"]:
            want[p["ref"]] = parts.get(p["ref"], p)
        for r in conns:
            want.setdefault(r, parts[r])
        for e in bd.get("ext_conns") or []:
            if e["ref"] in parts:
                want[e["ref"]] = parts[e["ref"]]
        key = next((k for k in g["boards"] if re.search(r"-%d(_|$)" % bno, k)), None)
        doc = g["boards"][key]["p"]
        log("\n" + "=" * 68)
        log("%s 板%d doc=%s 期望 %d" % (gname, bno, doc, len(want)))
        comps, raw = pcb_list(doc)
        if not comps:
            log("LIST 失败 " + raw[-120:]); results.append((bno, False)); continue
        by = {c.get("designator"): c for c in comps}

        # 1) add missing group-level ext header
        added = False
        for e in bd.get("ext_conns") or []:
            ref = e["ref"]
            if ref in by:
                continue
            h = ext_by_board.get(bno)
            if not h or h["ref"] != ref:
                log("  !! 缺 %s, ext_headers 无记录" % ref); break
            nets = json.dumps(h["pins"], ensure_ascii=False)
            rc, out = cli(["pcb", "add-component", "--window", WIN,
                           "--project", gname, "--doc", doc,
                           "--library", h["lib"], "--uuid", h["device"],
                           "--designator", ref, "--layer", "1",
                           "--rotation", "90", "--x", "107.5", "--y", "1614.173",
                           "--nets", nets], 600)
            d = jp(out) or {}
            if rc != 0 or not (d.get("result") or {}).get("primitiveId"):
                log("  !! add %s 失败 %s" % (ref, out[-160:])); results.append((bno, False)); break
            pid = d["result"]["primitiveId"]
            cli(["pcb", "modify", "--window", WIN, "--doc", doc, "--id", pid,
                 "--center", "--x", "107.5", "--y", "1614.173"], 300)
            log("  加排针 %s %s" % (ref, pid))
            added = True
        if bno in [x[0] for x in results if not x[1]]:
            continue
        if added:
            comps, _ = pcb_list(doc)
            by = {c.get("designator"): c for c in comps}

        miss = [r for r in want if r not in by]
        if miss:
            log("  !! 缺非排针件 %s，需完整落地" % miss[:6]); results.append((bno, False)); continue
        extra = [r for r in by if r not in want]
        if extra:
            log("  !! 多件 %s" % extra[:6])

        # 2) classify
        groups = defaultdict(list)       # (dx,dy) -> refs ready to bulk move
        per = []                         # (ref, dx, dy, rot, layer)
        for r, w in want.items():
            c = by[r]
            p = ctr(c)
            if not p:
                per.append((r, None, None, None, None)); continue
            dx, dy = p[0] - float(w["x"]), p[1] - float(w["y"])
            rot = int(c.get("rotation") or 0) % 180 != int(w["rot"]) % 180
            ly = int(c.get("layer") or 1) != int(w["layer"])
            if rot or ly or abs(dx) > 0.5 or abs(dy) > 0.5:
                groups[(round(dx, 1), round(dy, 1))].append(r)

        # 3) bulk move identical deltas (only if rot/layer already correct)
        moved = 0
        for (dx, dy), refs in sorted(groups.items(), key=lambda kv: -len(kv[1])):
            good = [r for r in refs
                    if int(by[r].get("rotation") or 0) % 180 == int(want[r]["rot"]) % 180
                    and int(by[r].get("layer") or 1) == int(want[r]["layer"])]
            if len(good) >= 2:
                ids = ",".join(by[r]["primitiveId"] for r in good)
                rc, out = cli(["pcb", "move", "--window", WIN, "--doc", doc,
                               "--ids", ids, "--dx", "%.3f" % (-dx),
                               "--dy", "%.3f" % (-dy)], 600)
                if rc != 0:
                    log("  !! move(correct dx=%.1f,dy=%.1f,n=%d) 失败 %s" %
                        (-dx, -dy, len(good), out[-120:]))
                    per.extend((r, dx, dy, None, None) for r in good)
                else:
                    log("  move correct dx=%.1f dy=%.1f n=%d OK" % (-dx, -dy, len(good)))
                    moved += len(good)
            else:
                per.extend((r, dx, dy, None, None) for r in refs)

        # 4) per-part patch + center
        nok = nfail = 0
        bad = []
        for i, (r, dx, dy, _, _) in enumerate(per, 1):
            c = by[r]
            w = want[r]
            pid = c.get("primitiveId")
            patch = {}
            if int(c.get("rotation") or 0) % 180 != int(w["rot"]) % 180:
                patch["rotation"] = int(w["rot"])
            if int(c.get("layer") or 1) != int(w["layer"]):
                patch["layer"] = int(w["layer"])
            if patch:
                rc1, o1 = cli(["pcb", "modify", "--window", WIN, "--doc", doc,
                               "--id", pid, "--patch", json.dumps(patch)], 300)
                if rc1 != 0:
                    nfail += 1; bad.append((r, "patch:" + o1[-60:])); continue
            rc2, o2 = cli(["pcb", "modify", "--window", WIN, "--doc", doc,
                           "--id", pid, "--center",
                           "--x", "%.3f" % float(w["x"]),
                           "--y", "%.3f" % float(w["y"])], 300)
            if rc2 != 0:
                nfail += 1; bad.append((r, "center:" + o2[-60:]))
            else:
                nok += 1
        log("  bulk moved=%d, per-part %d OK / %d FAIL" % (moved, nok, nfail))
        for r, wmsg in bad[:6]:
            log("    !! %s %s" % (r, wmsg))

        cli(["pcb", "save", "--window", WIN, "--doc", doc], 600)
        cli(["doc", "reload", "--window", WIN, "--doc", doc], 600)
        comps, raw = pcb_list(doc)
        by = {c.get("designator"): c for c in comps}
        miss = [] ; drift = 0 ; maxd = 0.0
        for r, w in want.items():
            c = by.get(r)
            if not c:
                miss.append(r); continue
            p = ctr(c)
            if not p:
                drift += 1; continue
            d = max(abs(p[0] - float(w["x"])), abs(p[1] - float(w["y"])))
            maxd = max(maxd, d)
            if d > 2.0:
                drift += 1
        ok = not miss and not extra and drift == 0
        log("  readback=%d want=%d miss=%d extra=%d drift=%d maxd=%.2f -> %s"
            % (len(comps), len(want), len(miss), len(extra), drift, maxd,
               "PASS" if ok else "FAIL"))
        results.append((bno, ok))

    npass = sum(1 for _, ok in results if ok)
    log("\n%s: %d/%d 板 PASS" % (gname, npass, len(results)))
    return 0 if npass == len(results) else 1


if __name__ == "__main__":
    raise SystemExit(main())
