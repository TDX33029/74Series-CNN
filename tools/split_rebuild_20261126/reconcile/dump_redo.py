#!/usr/bin/env python3
"""批量 dump Bak 工程需要重做的板（B04 / B06-B10），记录真实状态。

必须记录的关键字段（直接决定后面怎么干）：
  copperLayers  板子声明几层铜（用户要求必须 6）
  routedLines  真实走线数量（0 = 完全没走线）
  components   器件数量
  outline.bbox 板框尺寸（必须 100x82mm）
  rules        真实设计规则

用法：
  python -I reconcile/dump_redo.py --list .work/redo_boards.txt \
         --project 74CNN-BRD-Bak --outdir .work/dumps
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def sh(args, timeout=400):
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    try:
        r = subprocess.run(args, cwd=ROOT, env=env, capture_output=True,
                           text=True, encoding="utf-8", errors="replace",
                           timeout=timeout)
    except subprocess.TimeoutExpired:
        return None, "TIMEOUT"
    return r.stdout or "", (r.stderr or "") + (r.stdout or "")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--list", required=True,
                    help="每行 <name> <pcbUuid>")
    ap.add_argument("--project", required=True)
    ap.add_argument("--outdir", required=True)
    a = ap.parse_args()

    os.makedirs(a.outdir, exist_ok=True)
    rows = []
    for line in open(a.list, encoding="utf-8"):
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        parts = line.split()
        if len(parts) < 2:
            continue
        name, uuid = parts[0], parts[1]
        dst = os.path.join(a.outdir, "%s.json" % name)
        if os.path.isfile(dst):
            out("  skip %s (已存在)" % name)
            rows.append({"name": name, "uuid": uuid, "dump": dst})
            continue
        out("== dump %s (%s) ..." % (name, uuid))
        _o, raw = sh(["easyeda", "pcb", "dump", "--doc", uuid,
                      "--project", a.project, "--out", dst])
        if not os.path.isfile(dst):
            out("   !! 失败: %s" % raw[-300:])
            rows.append({"name": name, "uuid": uuid, "error": raw[-300:]})
            continue
        d = json.load(open(dst, encoding="utf-8"))
        bb = (d.get("outline") or {}).get("bbox") or {}
        rows.append({
            "name": name, "uuid": uuid, "dump": dst,
            "components": len(d.get("components") or []),
            "copperLayers": d.get("copperLayers"),
            "routedLines": d.get("routedLines"),
            "outline_bbox": bb,
            "rules": d.get("rules"),
        })
        out("   comps=%s cu=%s routed=%s bbox=%s"
            % (rows[-1]["components"], rows[-1]["copperLayers"],
               rows[-1]["routedLines"], bb))

    js = os.path.join(ROOT, ".work", "redo_state.json")
    json.dump(rows, open(js, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("\n-> %s" % js)

    out("\n%-14s %5s %5s %7s  %s" % ("name", "dev", "cu", "routed", "bbox"))
    for r in rows:
        if r.get("error"):
            out("%-14s  ERROR" % r["name"])
        else:
            out("%-14s %5s %5s %7s  %s"
                % (r["name"], r.get("components"), r.get("copperLayers"),
                   r.get("routedLines"),
                   json.dumps(r.get("outline_bbox"), ensure_ascii=False)))


if __name__ == "__main__":
    main()
