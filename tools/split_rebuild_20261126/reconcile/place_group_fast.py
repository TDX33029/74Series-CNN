#!/usr/bin/env python3
"""快速摆放一整板：一次 pcb list 取 primitiveId，逐件 patch + center，不回读。

为什么：
  `pcb_land2` 对每件都调 `pcb_comps`（pcb list），115 件产生 230+ 次读，
  队列被拖死，实测只有 5/111 定位成功。本脚本只读一次。

用法：
  python -I reconcile/place_group_fast.py --group B05 --board 1 --window <id>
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
ENV = dict(os.environ, MSYS_NO_PATHCONV="1")
CONN_HALF_OFF = 29.881


def log(s):
    print(s, flush=True)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def cli(args, timeout=240):
    r = subprocess.run(["easyeda"] + args, capture_output=True, text=True,
                       encoding="utf-8", errors="replace", env=ENV,
                       timeout=timeout)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def pcb_list(win, doc):
    rc, out = cli(["pcb", "list", "--window", win, "--doc", doc,
                   "--include-bbox"], 600)
    i = out.find("{")
    if i < 0:
        return []
    try:
        d = json.JSONDecoder().raw_decode(out[i:])[0]
    except Exception:
        return []
    return (d.get("result") or d).get("components") or []


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", required=True)
    ap.add_argument("--board", type=int, required=True)
    ap.add_argument("--window", required=True)
    ap.add_argument("--only", default="")
    a = ap.parse_args()

    sp = load(os.path.join(AUTH, "split_projects.json"))
    g = next(k for k in sp if k.upper().startswith(a.group.upper()))
    rec = sp[g]["boards"]
    key = next(k for k in rec if k.endswith("-%d_%s" % (a.board, g.split("A_")[1])) or
               k.endswith("-%d" % a.board))
    doc = rec[key]["p"]
    plan = load(os.path.join(AUTH, "%s_pcb_b%d.json" % (g, a.board)))
    parts = {p["ref"]: p for p in plan["parts"]}
    conns = plan.get("conns") or {}
    only = [x.strip() for x in a.only.split(",") if x.strip()]
    if only:
        parts = {k: v for k, v in parts.items() if k in only}
        conns = {k: v for k, v in conns.items() if k in only}

    comps = pcb_list(a.window, doc)
    byref = {c.get("designator"): c for c in comps}
    log("%s 板%d PCB=%d 计划=%d" % (g, a.board, len(comps), len(parts) + len(conns)))
    miss = [r for r in list(parts) + list(conns) if r not in byref]
    if miss:
        log("  !! 缺件 " + str(miss[:10]))
        return 2

    fail = []
    n = 0
    for ref, p in sorted(parts.items()):
        c = byref[ref]
        patch = {}
        if int(c.get("rotation") or 0) % 360 != int(p.get("rot") or 0) % 360:
            patch["rotation"] = int(p["rot"])
        if int(c.get("layer") or 1) != int(p["layer"] or 1):
            patch["layer"] = int(p["layer"])
        if patch:
            rc, out = cli(["pcb", "modify", "--window", a.window, "--doc", doc,
                           "--id", c["primitiveId"], "--patch", json.dumps(patch)], 180)
            if rc != 0:
                fail.append((ref, "patch " + out[-80:]))
                continue
        rc, out = cli(["pcb", "modify", "--window", a.window, "--doc", doc,
                       "--id", c["primitiveId"], "--center",
                       "--x", "%.4f" % p["x"], "--y", "%.4f" % p["y"]], 180)
        if rc != 0:
            fail.append((ref, "center " + out[-80:]))
        n += 1
        if n % 10 == 0:
            log("  placed %d fail %d" % (n, len(fail)))

    # 连接器：bbox 中心，按层/上下修正（K45）
    for cref, (cx, cy, clay) in conns.items():
        c = byref[cref]
        lay = int(clay)
        patch = {}
        # B05~B13 的 30p×2 接缝连接器在上下长边，长边沿 x，rot=0；
        # 不要照 B04R 的左侧 64p 连接器写成 90（会把 3000mil 长边竖起来，
        # 实测 B05A-1 产生 117 条 J1/J2 与 DIP 焊盘 0mil 的 Clearance）。
        if int(c.get("rotation") or 0) % 360 != 0:
            patch["rotation"] = 0
        if int(c.get("layer") or 1) != lay:
            patch["layer"] = lay
        if patch:
            rc, out = cli(["pcb", "modify", "--window", a.window, "--doc", doc,
                           "--id", c["primitiveId"], "--patch", json.dumps(patch)], 180)
            if rc != 0:
                fail.append((cref, "patch " + out[-80:]))
                continue
        ty = cy + (2.0 * CONN_HALF_OFF if lay == 2 else 0.0)
        ty -= (2.0 * CONN_HALF_OFF if cref in ("J3", "J4") else 0.0)
        rc, out = cli(["pcb", "modify", "--window", a.window, "--doc", doc,
                       "--id", c["primitiveId"], "--center",
                       "--x", "%.4f" % cx, "--y", "%.4f" % ty], 180)
        if rc != 0:
            fail.append((cref, "center " + out[-80:]))

    log("下发完成 fail=%d %s" % (len(fail), fail[:5]))
    if fail:
        return 1
    rc, out = cli(["doc", "reload", "--window", a.window, "--doc", doc], 600)
    log("reload rc=%d" % rc)
    return 0


if __name__ == "__main__":
    sys.exit(main())
