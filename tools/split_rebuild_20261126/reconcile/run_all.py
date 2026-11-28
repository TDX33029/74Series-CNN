#!/usr/bin/env python3
"""批量推进 B04A：每板前重启 EDA，一板一进程跑 place → layout → verify。

实测约束：EDA 连接器连续 10-20 次调用后会失速（board list 返回 0 块、
pcb list 返回空）。所以单板内部调用要尽量紧凑，跨板之间必须重启。
verify 返回 2 表示"读不到"（不是真的失败），这种情况重跑一次即可。

用法：
  python -I reconcile/run_all.py --from 4 --to 11
  python -I reconcile/run_all.py --only 5
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PLAN = os.path.join(ROOT, ".work", "auth", "B04_plan11.json")
LOG = os.path.join(ROOT, ".work", "auth", "run_all.log")


def out(s, fh=None):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    if fh:
        fh.write(s + "\n")
        fh.flush()
    sys.stdout.flush()


def boot():
    env = dict(os.environ, MSYS_NO_PATHCONV="1")
    r = subprocess.run([sys.executable, "-I",
                        os.path.join(ROOT, "reconcile", "boot_bak.py")],
                       capture_output=True, env=env, timeout=580)
    s = (r.stdout or b"").decode("utf-8", "replace")
    for line in s.splitlines():
        if line.startswith("WINDOW="):
            return line.split("=", 1)[1].strip()
    return None


def stage(board, st, win):
    env = dict(os.environ, MSYS_NO_PATHCONV="1", EDA_WIN=win)
    r = subprocess.run([sys.executable, "-I",
                        os.path.join(ROOT, "reconcile", "land_one.py"),
                        "--board", str(board), "--stage", st],
                       capture_output=True, env=env, timeout=560)
    return r.returncode, ((r.stdout or b"") + (r.stderr or b"")).decode("utf-8", "replace")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--from", dest="lo", type=int, default=1)
    ap.add_argument("--to", dest="hi", type=int, default=11)
    ap.add_argument("--only", type=int)
    a = ap.parse_args()

    plan = json.load(open(PLAN, encoding="utf-8"))
    allb = [b["board"] for b in plan["boards"]]
    targets = [a.only] if a.only else [b for b in allb if a.lo <= b <= a.hi]

    fh = open(LOG, "a", encoding="utf-8")
    out("=" * 100, fh)
    out("批量推进 %s   %s" % (targets, time.strftime("%Y-%m-%d %H:%M:%S")), fh)
    res = {}
    for b in targets:
        out("", fh)
        out("--- 板 %d ---" % b, fh)
        win = boot()
        if not win:
            out("  !! EDA 启动失败", fh)
            res[b] = "boot-fail"
            continue
        out("  window=%s" % win, fh)
        for st in ("place", "layout"):
            rc, txt = stage(b, st, win)
            for line in txt.splitlines():
                if line.strip() and not line.startswith("="):
                    out("  " + line, fh)
            if rc not in (0,):
                out("  !! %s 失败 rc=%d" % (st, rc), fh)
        # verify 允许重试一次（rc=2 是读不到，不是真失败）
        rc, txt = stage(b, "verify", win)
        if rc == 2:
            out("  verify 读不到，重启重试", fh)
            win = boot() or win
            rc, txt = stage(b, "verify", win)
        for line in txt.splitlines():
            if line.strip() and not line.startswith("="):
                out("  " + line, fh)
        res[b] = "OK" if rc == 0 else "FAIL(rc=%d)" % rc
    out("", fh)
    out("=" * 100, fh)
    out("汇总 %s" % res, fh)
    out("通过 %d/%d" % (sum(1 for v in res.values() if v == "OK"), len(res)), fh)
    fh.close()
    return 0 if all(v == "OK" for v in res.values()) else 1


if __name__ == "__main__":
    sys.exit(main())
