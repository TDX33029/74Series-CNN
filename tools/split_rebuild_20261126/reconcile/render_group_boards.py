#!/usr/bin/env python3
"""一组板的在线渲染 + 验收串行驱动（一次只碰一块板，独占 EDA）。

为什么需要：
  * 用户规则 E1：任何时刻只允许一个代理占用 EDA。手工逐板敲命令太慢，
    而并发渲染会串焦点、串网表。
  * B05 板4 的教训：`--stage all` 一气跑完一旦中途挂死，整板要重来。
    这里**分阶段跑**（clear→parts→wires→labels→conns→netlist），
    每阶段失败立即停并保留现场，便于定位。
  * 渲染完立刻 `accept_group.py` 做引脚级验收，不积压到后面。

用法：
  python -I reconcile/render_group_boards.py --group B06
  python -I reconcile/render_group_boards.py --group B06 --boards 3,4
  python -I reconcile/render_group_boards.py --group B06 --from 5
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
PY = sys.executable or "python"
STAGES = ["clear", "parts", "wires", "labels", "conns", "netlist"]


def log(s):
    try:
        print(s, flush=True)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"), flush=True)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def run(cmd, logpath, timeout=5400):
    with open(logpath, "w", encoding="utf-8", newline="\n") as f:
        r = subprocess.run(cmd, cwd=ROOT, stdout=f, stderr=subprocess.STDOUT,
                           timeout=timeout)
    return r.returncode


def tail(p, n=14):
    try:
        with open(p, encoding="utf-8", errors="replace") as f:
            return "".join(f.readlines()[-n:])
    except Exception:
        return ""


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", required=True)
    ap.add_argument("--boards", default="")
    ap.add_argument("--from", dest="fromb", type=int, default=1)
    ap.add_argument("--to", dest="tob", type=int, default=0)
    ap.add_argument("--stages", default=",".join(STAGES))
    a = ap.parse_args()

    sp = load(os.path.join(AUTH, "split_projects.json"))
    g = next((k for k in sp if k.upper().startswith(a.group.upper())), None)
    if not g:
        raise SystemExit("未知组 %s" % a.group)
    build = load(os.path.join(AUTH, "%s_build.json" % g))
    nb = build["n_boards"]
    boards = ([int(x) for x in a.boards.split(",") if x.strip()]
              if a.boards else list(range(a.fromb, (a.tob or nb) + 1)))
    rec = sp[g].get("boards") or {}
    stages = [s.strip() for s in a.stages.split(",") if s.strip()]

    log("=" * 74)
    log("%s  板 %s  阶段 %s" % (g, boards, stages))
    log("=" * 74)

    failed = []
    for bno in boards:
        bn = "%s-%d_%s" % (g.split("A_")[0] + "A", bno, g.split("A_")[1])
        info = rec.get(bn) or {}
        page = info.get("pg")
        if not page:
            log("板%-2d !! 缺 pg（未建板？）" % bno)
            failed.append((bno, "no page"))
            continue
        log("")
        log("---- 板 %d  page=%s ----" % (bno, page))
        bad = None
        for st in stages:
            lp = os.path.join(ROOT, ".work", "logs",
                              "%s_b%d_%s.log" % (g, bno, st))
            os.makedirs(os.path.dirname(lp), exist_ok=True)
            cmd = [PY, "-I", os.path.join(HERE, "render_group.py"),
                   "--group", g, "--board", str(bno), "--page", page,
                   "--stage", st]
            t0 = time.time()
            rc = run(cmd, lp)
            dt = time.time() - t0
            mark = "ok" if rc == 0 else "FAIL"
            log("   %-8s %-4s %5.1fs" % (st, mark, dt))
            if rc != 0:
                log(tail(lp, 18))
                bad = "%s rc=%d" % (st, rc)
                break
        if bad:
            failed.append((bno, bad))
            continue
        # 立即验收
        lp = os.path.join(ROOT, ".work", "logs", "%s_b%d_accept.log" % (g, bno))
        cmd = [PY, "-I", os.path.join(HERE, "accept_group.py"),
               "--group", g, "--board", str(bno)]
        rc = run(cmd, lp, timeout=600)
        out = tail(lp, 8)
        log("   accept   %s" % ("PASS" if rc == 0 else "FAIL"))
        if rc != 0:
            log(out)
            failed.append((bno, "accept"))
        else:
            log("   " + [l for l in out.strip().split("\n") if "PASS" in l][-1]
                if any("PASS" in l for l in out.split("\n")) else "")

    log("")
    log("=" * 74)
    log("完成: %d 板处理，%d 板失败" % (len(boards), len(failed)))
    for b, why in failed:
        log("  板%-2d %s" % (b, why))
    return 0 if not failed else 1


if __name__ == "__main__":
    sys.exit(main())
