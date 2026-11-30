#!/usr/bin/env python3
"""只读审计 B05~B13 每块板的实际 Board 名 / PCB 名，按 pcbUuid 对账。

用法：python -I reconcile/audit_board_names.py [--json]
"""
from __future__ import annotations
import argparse, json, os, re, subprocess, sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")


def cli(args, timeout=180):
    r = subprocess.run(["easyeda"] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV, timeout=timeout)
    return (r.stdout or "") + (r.stderr or "")


def jparse(out):
    i = out.find("{")
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(out[i:])[0]
    except Exception:
        return None


def cur_window():
    d = jparse(cli(["health"], 120)) or {}
    for w in (((d.get("found") or {}).get("raw") or {}).get("windows") or []):
        if w.get("windowId"):
            return w["windowId"]
    return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--json", action="store_true")
    ap.add_argument("--update", action="store_true", help="把实测 board/pcb 名回写 split_projects.json")
    a = ap.parse_args()
    sp = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
    groups = [k for k in sp if re.match(r"B(0[5-9]|1[0-3])A_", k)]
    w = cur_window()
    rows, bad = [], []
    for k in groups:
        rec = sp[k]
        proj = rec.get("uuid")
        exp = {v.get("p"): (name, v) for name, v in rec.get("boards", {}).items() if v.get("p")}
        opened = cli(["project", "open", "--window", w, "--project-uuid", proj,
                      "--allow-discard-unsaved", "--skip-version-check"], 600)
        info = jparse(cli(["project", "info"], 120)) or {}
        cur = ((info.get("context") or {}).get("projectUuid"))
        if cur != proj:
            bad.append({"group": k, "issue": "project未切到目标", "current": cur,
                        "openTail": opened[-300:]})
            continue
        d = jparse(cli(["board", "list", "--project", proj]))
        boards = ((d or {}).get("result") or {}).get("boards") or []
        for b in boards:
            pcb = b.get("pcbUuid")
            target, meta = exp.get(pcb, (None, None))
            row = {"group": k, "pcb": pcb, "board": b.get("name"),
                   "pcb_name": b.get("pcbName"), "sch_name": b.get("schematicName"),
                   "target": target}
            rows.append(row)
            if not target:
                row["issue"] = "pcb未在映射表"
            else:
                probs = []
                if b.get("name") != target:
                    probs.append("board")
                if b.get("pcbName") != target + "_PCB":
                    probs.append("pcb")
                if b.get("schematicName") != target + "_SCH":
                    probs.append("sch")
                if probs:
                    row["issue"] = "+".join(probs)
            if row.get("issue"):
                bad.append(row)
        if len(boards) != len(exp):
            bad.append({"group": k, "issue": "板数不符", "actual": len(boards), "expected": len(exp)})
    if a.update:
        for r in rows:
            if r.get("target") and r["target"] in sp.get(r["group"], {}).get("boards", {}):
                b = sp[r["group"]]["boards"][r["target"]]
                b["board_name_in_eda"] = r["board"]
                b["pcb_name_in_eda"] = r["pcb_name"]
                b["sch_name_in_eda"] = r.get("sch_name") or ""
        json.dump(sp, open(os.path.join(AUTH, "split_projects.json"), "w",
                           encoding="utf-8", newline="\n"), ensure_ascii=False, indent=1)
    if a.json:
        print(json.dumps({"rows": rows, "bad": bad}, ensure_ascii=False, indent=1))
    else:
        for r in rows:
            flag = "OK " if not r.get("issue") else "BAD"
            print("%s %-14s pcb=%-14s board=%-20s pcbName=%-24s schName=%-24s %s" % (
                flag, r["group"], r["target"] or "?", r["board"] or "", r["pcb_name"] or "",
                r.get("sch_name") or "", r.get("issue", "")))
        print("\n总板 %d，异常 %d" % (len([r for r in rows if "target" in r]), len(bad)))
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
