#!/usr/bin/env python3
"""在独立工程里补齐一组板（B05~B13 重建用）。

为什么单独建工程：
  * 2026-11-30 实测：把 52 块新板塞进 70MB 的 74CNN-BRD-1129 里，
    `board new` 会把源板 B05-1_POOL1 改名成 B05A-1_POOL1 并复用旧 PCB23，
    新建的 PCB123 变成孤儿 —— 默认名冲突 + 工程过大。
  * 独立工程里 `board new` 稳定（只出现 K17 的板名不生效，不影响功能）。

用法：
  python -I reconcile/make_group_boards_sep.py --group B05 --project <uuid> --count 4
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")


def log(s):
    try:
        print(s, flush=True)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"), flush=True)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save(p, o):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        json.dump(o, f, ensure_ascii=False, indent=1)


def cli(args, timeout=600):
    r = subprocess.run(["easyeda"] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV,
                       timeout=timeout)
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
    out = cli(["health"], 120)
    d = jparse(out) or {}
    ws = (((d.get("found") or {}).get("raw") or {}).get("windows") or [])
    for w in ws:
        if w.get("windowId"):
            return w["windowId"]
    m = re.search(r"Connected now:\s*([0-9a-f-]{36})", out)
    return m.group(1) if m else None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", required=True)
    ap.add_argument("--project", required=True)
    ap.add_argument("--count", type=int, required=True)
    a = ap.parse_args()

    sp = load(os.path.join(AUTH, "split_projects.json"))
    key = next(k for k in sp if k.upper().startswith(a.group.upper()))
    rec = sp[key].setdefault("boards", {})
    sp[key]["uuid"] = a.project
    save(os.path.join(AUTH, "split_projects.json"), sp)

    suffix = key.split("A_", 1)[1] if "A_" in key else key
    for i in range(1, a.count + 1):
        bn = "%s-%d_%s" % (key.split("A_")[0] + "A", i, suffix)
        if bn in rec and rec[bn].get("pg"):
            log("  %-18s 已存在 pg=%s" % (bn, rec[bn]["pg"]))
            continue
        w = cur_window()
        if not w:
            log("  !! 没有连接的 EDA 窗口")
            return 2
        # 板名不生效（K17），但请求名仍写正确，便于人工识别
        out = cli(["board", "new", "--window", w, "--project", a.project,
                   "--name", "B05R_%s-%d" % (suffix, i)], 300)
        d = jparse(out) or {}
        r = d.get("result") or {}
        if not (r.get("pcbUuid") and r.get("schematicPageUuid")):
            log("  !! %s 建板失败: %s" % (bn, out[-220:].replace("\n", " ")))
            return 3
        rec[bn] = {
            "s": r.get("schematicUuid"),
            "p": r.get("pcbUuid"),
            "pg": r.get("schematicPageUuid"),
            "board_name_in_eda": r.get("boardName") or "?",
        }
        save(os.path.join(AUTH, "split_projects.json"), sp)
        log("  %-18s page=%s pcb=%s eda=%s" % (bn, rec[bn]["pg"], rec[bn]["p"],
                                               rec[bn]["board_name_in_eda"]))
        time.sleep(2)
    log("  -> %s 共 %d 板已登记" % (key, len(rec)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
