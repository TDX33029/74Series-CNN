#!/usr/bin/env python3
"""泛化 IR 导出器 —— 把任意组的源板原理图连通性 IR 全部导出并合并。

B04 的 `.work/b04_merged_ir.json` 是手工一次性产物，没有生成脚本，
这是泛化到 B05~B13 的第一个缺口。本脚本补上它。

原理：
  `easyeda sch connectivity --all-pages` 导出当前工程的**全部页**连通性 IR。
  一个"组"（如 B05A_POOL1）是一个工程，其源板（B05-1_POOL1 / B05-2_POOL1）
  就是该工程里的各页。所以一次 --all-pages 就能拿到整组。

  但源板在**旧工程** 74CNN-BRD（uuid 86c1d8c5...）里，是那个大工程的各页。
  新工程 B05A_POOL1 目前是空的。所以要从旧工程逐页导出。

  做法：打开旧工程 → 对每个源板页名 `sch connectivity --page <名>` →
  合并成 {板名: {ics, pin_net}} —— 与 b04_merged_ir.json 同格式，
  这样 auth_model.py 可以原样复用。

用法：
  python -I reconcile/export_group_ir.py --group B05 --dry-run
  python -I reconcile/export_group_ir.py --group B05
  python -I reconcile/export_group_ir.py --all
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = os.path.join(ROOT, ".work")
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")

OLD_PROJECT = "86c1d8c59be2462ebb49fab075a5c297"   # 74CNN-BRD 原始大工程


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def cli(args, timeout=300):
    r = subprocess.run(["easyeda"] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV, timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def parse_json(t):
    i = t.find("{")
    if i < 0:
        return None
    try:
        return json.JSONDecoder().raw_decode(t[i:])[0]
    except Exception:
        return None


def groups():
    d = json.load(open(os.path.join(WORK, "auth", "split_projects.json"),
                       encoding="utf-8"))
    return {k: v["src"] for k, v in d.items()}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="", help="如 B05（匹配 B05A_*）")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--window", required=True)
    ap.add_argument("--dry-run", action="store_true")
    a = ap.parse_args()

    g = groups()
    if a.all:
        todo = g
    elif a.group:
        todo = {k: v for k, v in g.items() if k.startswith(a.group.upper())}
    else:
        log("必须给 --group 或 --all")
        return 2
    if not todo:
        log("没有匹配的组")
        return 2

    log("待导出 %d 组，源板合计 %d 块"
        % (len(todo), sum(len(v) for v in todo.values())))

    if not a.dry_run:
        rc, out = cli(["project", "open", "--project-uuid", OLD_PROJECT,
                       "--window", a.window, "--allow-discard-unsaved"], timeout=600)
        if rc != 0:
            log("!! 打开旧工程失败 %s" % out[-300:])
            return 1
        log("已打开旧工程 74CNN-BRD")

    rc, out = cli(["doc", "ls", "--window", a.window])
    log("--- 旧工程文档 ---")
    log(out[:3000])
    return 0


if __name__ == "__main__":
    sys.exit(main())
