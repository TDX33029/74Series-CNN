#!/usr/bin/env python3
"""B05~B13 离线闸门 —— 渲染原理图之前的强制校验（不碰 EDA）。

仿 B04 的 reconcile/gate.py，但有针对性：B04 吃过「改了 build 没重跑
conn_pinmap，285 个跨板网里 234 个没接上，验证脚本还报 100%」的亏，
所以 C4 是核心。

七项检查：
  C1 器件覆盖：所有新板器件集合 = 组模型器件 − 源板连接器，零重复零遗漏
  C2 每板 front 只有 IC/LED、back 只有 Q/R（用户铁律 C1）
  C3 所有网名在模型网名集合内（防拼错）
  C4 **所有跨板网 100% 被接缝覆盖**（关键）
  C5 接缝两端网集合一致 + 每侧 ≤100
  C6 每板 seam_up/seam_dn 与接缝表一致
  C7 端口/电源网处理正确

用法：
  python -I reconcile/gate_group.py --all
  python -I reconcile/gate_group.py --group B05
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}
SEAM_CAP = 100


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def ispwr(nm):
    return nm in PWR or nm.endswith("::GND")


def check_group(gname):
    # 优先用重编号后的模型（位号已全局唯一）；没有则退回原模型
    mp = os.path.join(AUTH, "%s_model_renum.json" % gname)
    if not os.path.exists(mp):
        mp = os.path.join(AUTH, "%s_model.json" % gname)
    pp = os.path.join(AUTH, "%s_plan.json" % gname)
    bp = os.path.join(AUTH, "%s_build.json" % gname)
    for p in (mp, pp, bp):
        if not os.path.exists(p):
            return ["缺文件 %s" % os.path.basename(p)], {}

    model = json.load(open(mp, encoding="utf-8"))
    plan = json.load(open(pp, encoding="utf-8"))
    build = json.load(open(bp, encoding="utf-8"))
    devs = model["devices"]
    nets = model["nets"]
    errs = []
    stat = {}

    # ---- C1 器件覆盖 ----
    # 期望：模型里除 CONN 外的全部器件，恰好出现一次
    want = {d["ref"] for d in devs if d["kind"] != "CONN"}
    got = []
    for bd in build["boards"]:
        for x in bd["front"] + bd["back"]:
            got.append(x["ref"])
    dup = [r for r, c in collections.Counter(got).items() if c > 1]
    miss = sorted(want - set(got))
    extra = sorted(set(got) - want)
    if dup:
        errs.append("C1 重复位号 %d 个: %s" % (len(dup), dup[:8]))
    if miss:
        errs.append("C1 漏器件 %d 个: %s" % (len(miss), miss[:8]))
    if extra:
        errs.append("C1 多出器件 %d 个: %s" % (len(extra), extra[:8]))
    stat["C1"] = "%d 器件 / 期望 %d" % (len(got), len(want))

    # ---- C2 正面只有 IC/LED，背面只有 Q/R ----
    c2 = []
    for bd in build["boards"]:
        for x in bd["front"]:
            if x["kind"] not in ("IC", "LED"):
                c2.append(("front", bd["board"], x["ref"], x["kind"]))
        for x in bd["back"]:
            if x["kind"] not in ("Q", "R"):
                c2.append(("back", bd["board"], x["ref"], x["kind"]))
    if c2:
        errs.append("C2 安放面错 %d 处: %s" % (len(c2), c2[:6]))
    stat["C2"] = "正面 IC+LED / 背面 Q+R"

    # ---- C3 网名合法性 ----
    allnets = set(nets)
    c3 = []
    for bd in build["boards"]:
        for nm in bd["nets"]:
            if nm not in allnets:
                c3.append((bd["board"], nm))
    if c3:
        errs.append("C3 未知网名 %d 处: %s" % (len(c3), c3[:6]))
    stat["C3"] = "%d 网名全部合法" % len(allnets)

    # ---- C4 所有跨板网 100% 被接缝覆盖（核心） ----
    dev_board = {}
    for bd in build["boards"]:
        for x in bd["front"] + bd["back"]:
            dev_board[x["ref"]] = bd["board"]
    ref_idx = {d["ref"]: i for i, d in enumerate(devs)}
    xnets = set()
    for nm, mem in nets.items():
        if ispwr(nm):
            continue
        bs = set()
        for i, _pin in mem:
            r = devs[i]["ref"]
            b = dev_board.get(r)
            if b is not None:
                bs.add(b)
        if len(bs) > 1:
            xnets.add(nm)
    covered = set()
    for s in plan["seams"]:
        covered |= set(s["nets"])
    uncovered = sorted(xnets - covered)
    if uncovered:
        errs.append("C4 跨板网未被接缝覆盖 %d 个: %s"
                    % (len(uncovered), uncovered[:8]))
    stat["C4"] = "跨板网 %d，已覆盖 %d" % (len(xnets), len(xnets & covered))

    # ---- C5 接缝：每侧 <=100 + 两端网集合一致 ----
    c5 = []
    for s in plan["seams"]:
        if s["n"] > SEAM_CAP:
            c5.append((s["seam"], s["n"], "超上限"))
        a, b = [int(x) for x in s["seam"].split("|")]
        nxt = next((x for x in plan["seams"] if x["seam"] == s["seam"]), None)
        if nxt is None:
            continue
        # 两端：boa = 板 a 的 seam_dn，板 b 的 seam_up
        bd_a = build["boards"][a - 1]
        bd_b = build["boards"][b - 1]
        if set(bd_a["seam_dn"]) != set(s["nets"]):
            c5.append((s["seam"], "板%d seam_dn 不一致" % a,
                       len(bd_a["seam_dn"]), len(s["nets"])))
        if set(bd_b["seam_up"]) != set(s["nets"]):
            c5.append((s["seam"], "板%d seam_up 不一致" % b,
                       len(bd_b["seam_up"]), len(s["nets"])))
    if c5:
        errs.append("C5 接缝异常 %d 处: %s" % (len(c5), c5[:6]))
    stat["C5"] = "接缝 %d 道，最大 %d" % (
        len(plan["seams"]),
        max((s["n"] for s in plan["seams"]), default=0))

    # ---- C6 首板 seam_up 空 / 末板 seam_dn 空 ----
    c6 = []
    if build["boards"][0]["seam_up"]:
        c6.append("首板 seam_up 非空")
    if build["boards"][-1]["seam_dn"]:
        c6.append("末板 seam_dn 非空")
    if c6:
        errs.append("C6 %s" % c6)
    stat["C6"] = "首末板接缝端点正确"

    # ---- C7 电源网 ----
    c7 = []
    for bd in build["boards"]:
        for p in bd["power"]:
            if not ispwr(p):
                c7.append((bd["board"], p))
        if not bd["power"]:
            c7.append((bd["board"], "无电源网"))
    if c7:
        errs.append("C7 电源网异常 %d 处: %s" % (len(c7), c7[:6]))
    stat["C7"] = "每板电源网 %s" % (
        sorted({tuple(b["power"]) for b in build["boards"]})[:3])

    return errs, stat


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()

    sp = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
    todo = ([k for k in sp if k != "B04A_CONV1"] if a.all
            else [k for k in sp if k.upper().startswith(a.group.upper())])
    if not todo:
        log("无匹配组")
        return 2

    total_bad = 0
    summary = []
    for gname in todo:
        errs, stat = check_group(gname)
        if errs:
            total_bad += 1
            log("%-14s FAIL" % gname)
            for e in errs:
                log("   " + e)
        else:
            log("%-14s PASS   %s" % (gname, " | ".join(
                "%s=%s" % (k, v) for k, v in stat.items())))
        summary.append({"group": gname, "ok": not errs,
                        "errors": errs, "stat": stat})

    json.dump(summary, open(os.path.join(AUTH, "gate_group_report.json"), "w",
                            encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    log("")
    log("合计 %d 组，%d 组 FAIL" % (len(todo), total_bad))
    return 0 if total_bad == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
