#!/usr/bin/env python3
"""单板骨架探针：一个进程只读一块板（EDA 连续调用约 10-20 次后会失速，
所以必须一板一进程）。

用法：
  python -I reconcile/probe.py --board 3
输出一行 JSON，便于外层脚本汇总。
"""
import argparse
import json
import os
import subprocess
import sys

PROJ = "55e025f4a40c4e6bbd30f7418396e7c3"
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UUIDS = os.path.join(ROOT, ".work", "auth", "b04a_uuids.json")


def call(*args):
    win = os.environ.get("EDA_WIN")
    cmd = ["easyeda"] + list(args) + ["--project", PROJ]
    if win:
        cmd += ["--window", win]
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    r = subprocess.run(cmd, capture_output=True, env=env, timeout=120)
    s = (r.stdout or b"").decode("utf-8", "replace")
    i = s.find("{")
    if i < 0:
        return None
    try:
        d = json.JSONDecoder().raw_decode(s[i:])[0]
        return d if d.get("ok") else None
    except Exception:
        return None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, required=True)
    a = ap.parse_args()
    name = "B04A-%d_CONV1" % a.board

    # 优先用缓存里的 uuid（board list 也占调用配额，能省则省）
    cache = {}
    if os.path.isfile(UUIDS):
        cache = json.load(open(UUIDS, encoding="utf-8"))
    if name in cache:
        b = {"pcbUuid": cache[name]["pcb"],
             "schematicUuid": cache[name]["sch"], "name": name}
    else:
        d = call("board", "list")
        if not d:
            print(json.dumps({"board": name, "err": "board-list"}))
            return 1
        bm = {b["name"]: b for b in (d.get("result") or {}).get("boards") or []}
        if name not in bm:
            print(json.dumps({"board": name, "err": "not-found"}))
            return 1
        b = bm[name]

    o = (call("pcb", "outline-get", "--doc", b["pcbUuid"]) or {}).get("result") or {}
    l = (call("pcb", "layers", "--doc", b["pcbUuid"]) or {}).get("result") or {}
    p = (call("pcb", "pour-list", "--doc", b["pcbUuid"]) or {}).get("result") or {}
    c = (call("pcb", "list", "--doc", b["pcbUuid"]) or {}).get("result") or {}

    pgs = (call("sch", "pages") or {}).get("result") or {}
    pg = None
    for q in pgs.get("pages") or []:
        if q.get("parentSchematicUuid") == b["schematicUuid"]:
            pg = q["uuid"]
            break
    sr = []
    if pg:
        s2 = (call("sch", "list", "--doc", pg) or {}).get("result") or {}
        sr = sorted(x.get("designator") for x in s2.get("components") or []
                    if x.get("componentType") == "part")

    rec = {
        "board": name, "pcb": b["pcbUuid"], "sch": b["schematicUuid"], "pg": pg,
        "w": o.get("width"), "h": o.get("height"),
        "cu": l.get("copperLayerCount"),
        "pours": len(p.get("pours") or []),
        "pcb_refs": sorted(x.get("designator")
                           for x in c.get("components") or []),
        "sch_refs": sr,
    }
    print(json.dumps(rec))
    return 0


if __name__ == "__main__":
    sys.exit(main())
