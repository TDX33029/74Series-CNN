#!/usr/bin/env python3
"""B07~B13 全流程一键串行驱动：打开工程 → 建板 → 逐板渲染 → 逐板验收。

设计要点（全部来自本轮实战踩坑）：
  1. **windowId 每次重连都变**（AGENTS.md I 节）。这里每次都从
     `easyeda health` / 桥的 /eda-windows 现取，绝不写死。
  2. **`project open` 三个参数缺一不可**：`--window` + `--project-uuid`
     + `--allow-discard-unsaved`（B06 实测：少一个就报错）。
  3. **建板前必须先把工程在 EDA 里打开**，否则 `board new` 报
     `NO_CONNECTOR`（B06 实测）。
  4. 建板 uuid 由 `make_group_boards.py` 边建边落盘，中途挂死也不会丢。
  5. 每块板渲染完**立刻**验收，不积压 —— 失败马上停该组，保留现场。
  6. 全程串行，绝不同时占用 EDA（用户铁律 E1）。

用法：
  python -I reconcile/run_remaining_groups.py
  python -I reconcile/run_remaining_groups.py --groups B07,B08
  python -I reconcile/run_remaining_groups.py --groups B12 --no-make
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
import urllib.request

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
PY = sys.executable or "python"
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")


def log(s):
    try:
        print(s, flush=True)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"), flush=True)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def cur_window():
    """取当前真正连着的 windowId。

    坑：桥的 /eda-windows 会返回**上一个** windowId（EDA 重连后它没刷新），
    CLI 用它就会报 STALE_WINDOW 并打印真实 id。所以这里先试桥，
    再用 `easyeda health` 的报错/输出交叉验证，取 CLI 认的那个。
    """
    import re
    # 1) 用 CLI 探一次：故意不带 --window，让它自己报出当前连接
    rc, out = run(["easyeda", "health"], timeout=120)
    m = re.search(r"Connected now:\s*([0-9a-f-]{36})", out)
    if m:
        return m.group(1)
    m = re.search(r"([0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12})",
                  out)
    if m:
        return m.group(1)
    # 2) 退化为桥的列表
    for port in range(49620, 49630):
        try:
            d = json.load(urllib.request.urlopen(
                "http://127.0.0.1:%d/eda-windows" % port, timeout=5))
            ws = [w for w in (d.get("windows") or []) if w.get("connected")]
            if ws:
                return ws[0]["windowId"]
        except Exception:
            continue
    return None


def run(cmd, timeout=3600, quiet=True):
    r = subprocess.run(cmd, cwd=ROOT, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV,
                       timeout=timeout)
    return r.returncode, ((r.stdout or "") + (r.stderr or ""))


def open_project(uuid):
    """打开工程。windowId 会被 CLI 的『已重连』提示判定为过期，
    所以每轮都**重新现取**，并在遇到 STALE_WINDOW 时重试（AGENTS.md I 节）。"""
    last = ""
    for attempt in range(5):
        w = cur_window()
        if not w:
            time.sleep(5)
            continue
        rc, out = run(["easyeda", "project", "open", "--window", w,
                       "--project-uuid", uuid,
                       "--allow-discard-unsaved", "--skip-version-check"],
                      timeout=900)
        if '"opened": true' in out or '"verified": true' in out:
            return True, w
        last = out
        stale = ("is not connected" in out or "STALE_WINDOW" in out
                 or "window IDs change" in out)
        log("    open 失败 try%d%s: %s"
            % (attempt + 1, "(stale)" if stale else "",
               out[-120:].replace("\n", " ")))
        time.sleep(8 if stale else 4)
    return False, last


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--groups", default="B07,B08,B09,B10,B11,B12,B13")
    ap.add_argument("--no-make", action="store_true",
                    help="跳过建板（板已存在时用）")
    a = ap.parse_args()
    groups = [g.strip() for g in a.groups.split(",") if g.strip()]

    sp = load(os.path.join(AUTH, "split_projects.json"))
    results = []
    for g in groups:
        full = next((k for k in sp if k.upper().startswith(g.upper())), None)
        if not full:
            log("!! 未知组 %s" % g)
            results.append((g, "unknown"))
            continue
        uuid = sp[full]["uuid"]
        log("")
        log("=" * 74)
        log("组 %s  工程 %s" % (full, uuid))
        log("=" * 74)

        ok, w = open_project(uuid)
        log("  打开工程: %s (window %s)" % ("OK" if ok else "FAIL", w))
        if not ok:
            results.append((full, "open-fail"))
            continue

        if not a.no_make:
            rc, out = run([PY, "-I", "-u", os.path.join(HERE,
                           "make_group_boards.py"), "--group", g], timeout=3600)
            tail = [l for l in out.strip().split("\n") if l.strip()][-3:]
            log("  建板: rc=%d  %s" % (rc, " | ".join(tail)))
            if rc != 0:
                results.append((full, "make-fail"))
                continue

        rc, out = run([PY, "-I", "-u", os.path.join(HERE,
                       "render_group_boards.py"), "--group", g], timeout=21600)
        # 只回显关键行，避免日志爆炸
        for line in out.split("\n"):
            if (line.startswith("---- ") or "accept   " in line
                    or line.startswith("  板") or line.startswith("完成:")
                    or line.startswith("   ") and ("FAIL" in line or "!!" in line)):
                log(line)
        log("  渲染+验收: rc=%d" % rc)
        results.append((full, "ok" if rc == 0 else "render-fail"))

    log("")
    log("=" * 74)
    log("总计")
    for g, s in results:
        log("  %-14s %s" % (g, s))
    bad = [g for g, s in results if s != "ok"]
    return 0 if not bad else 1


if __name__ == "__main__":
    sys.exit(main())
