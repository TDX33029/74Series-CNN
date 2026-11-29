#!/usr/bin/env python3
"""为 B05~B13 各组建齐 N 块板（每板 = 一张原理图图纸 + 一块 PCB）。

背景与约束：
  * 用户规则 B1：每板 4 个 30p×2 连接器，两块向上两块向下 —— 建板阶段
    只建空板，连接器由 render_group.py 的 conns 阶段放。
  * `board new` 会把板名交给宿主，但宿主**经常拒绝改名**（实测 B05A-4：
    返回 ok=false，连 Board4->T1 都失败）。所以这里不依赖改名：
    只要板数齐、uuid 记录齐就继续，板名只在 EDA 里显示不同，
    render_group.py 一律用 --page 显式指定图纸，不按板名找。
  * 每建一块就立刻读回 uuid 并**追加落盘**（split_projects.json），
    这样中途挂死也不会丢掉已建好的板的 uuid。
  * 严禁并发：本脚本每块板串行执行，一次只发一个写请求。

用法：
  python -I reconcile/make_group_boards.py --group B06
  python -I reconcile/make_group_boards.py --group B06 --check
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")


def log(s):
    try:
        print(s, flush=True)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"), flush=True)


def cli(args, timeout=400):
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


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def save(p, o):
    with open(p, "w", encoding="utf-8", newline="\n") as f:
        json.dump(o, f, ensure_ascii=False, indent=1)


def board_list(proj):
    out = cli(["board", "list", "--project", proj], timeout=300)
    d = jparse(out) or {}
    return ((d.get("result") or d).get("boards") or [])


def make(group, want, dry):
    sp = load(os.path.join(AUTH, "split_projects.json"))
    key = next((k for k in sp if k.upper().startswith(group.upper())), None)
    if not key:
        log("未知组 %s" % group)
        return 2
    proj = sp[key]["uuid"]
    build = load(os.path.join(AUTH, "%s_build.json" % key))
    n = build["n_boards"]
    if want:
        n = want
    log("=" * 70)
    log("%s  工程 %s  目标 %d 块板" % (key, proj, n))

    rec = sp[key].setdefault("boards", {}) or {}
    sp[key]["boards"] = rec

    have = board_list(proj)
    log("  现有板 %d" % len(have))
    # 已有板按顺序配给 B<group>-<i>
    used = {v.get("board_name_in_eda") for v in rec.values()
            if v.get("board_name_in_eda")}
    for b in have:
        if b["name"] in used:
            continue
    missing = n - len(rec)
    log("  已记录 %d，还需建 %d" % (len(rec), max(0, missing)))
    if dry:
        return 0

    for i in range(1, n + 1):
        bn = "%s-%d_%s" % (key.split("A_")[0] + "A", i,
                           key.split("A_")[1]) if "A_" in key else \
             "%s-%d" % (key, i)
        if bn in rec and rec[bn].get("pg"):
            log("  %-16s 已存在 pg=%s" % (bn, rec[bn]["pg"]))
            continue
        ok = False
        for attempt in range(2):
            out = cli(["board", "new", "--project", proj, "--name", bn])
            d = jparse(out) or {}
            r = d.get("result") or {}
            if r.get("schematicPageUuid") and r.get("pcbUuid"):
                rec[bn] = {
                    "s": r.get("schematicUuid"),
                    "p": r.get("pcbUuid"),
                    "pg": r.get("schematicPageUuid"),
                    "board_name_in_eda": r.get("name") or bn,
                }
                sp[key]["boards"] = rec
                save(os.path.join(AUTH, "split_projects.json"), sp)
                log("  %-16s 新建 pg=%s pcb=%s (昆主名 %s)"
                    % (bn, r["schematicPageUuid"], r["pcbUuid"],
                       r.get("name")))
                ok = True
                break
            log("  %-16s 建板失败 try%d: %s"
                % (bn, attempt + 1, (out or "")[-160:].replace("\n", " ")))
            time.sleep(3)
        if not ok:
            log("  !! %s 建不出来，中止（已建部分已落盘）" % bn)
            return 1
    log("  -> 共 %d 块已记录" % len(rec))
    return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", required=True)
    ap.add_argument("--want", type=int, default=0)
    ap.add_argument("--check", action="store_true")
    a = ap.parse_args()
    return make(a.group, a.want, a.check)


if __name__ == "__main__":
    sys.exit(main())
