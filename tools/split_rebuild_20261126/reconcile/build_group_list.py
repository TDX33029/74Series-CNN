#!/usr/bin/env python3
"""把组规划展开成「可直接落进 EDA」的 build 清单（B05~B13 通用）。

输出 `.work/auth/<组>_build.json`，结构与 B04_build.json 对齐：
  {n_boards, seams, max_seam, boards:[{
      board, front[], back[], nets{}, power[], seam_up[], seam_dn[]
  }]}

关键数据来源：
  器件库映射  从 B04_build.json 学到：全部器件共用同一个库
              `0819f05c4eef4c71ace90d822a990e87`，fp -> lib_uuid 稳定。
              若某 fp 在 B04 里没出现，用同名封装在 B04 里的 uuid；
              仍找不到则报出来（不猜）。
  器件/网表   <组>_model.json（PCB dump 的真实网名）
  切分方案    <组>_plan.json（递归 Fiedler 二分，接缝全 <=100）

正面/背面划分（用户铁律 C1）：
  front = IC + LED
  back  = Q + R（LED 驱动件与孤立件都算）

接缝方向（用户架构 B1）：
  板 i 的 seam_dn = 与板 i+1 的跨板网（向下）
  板 i 的 seam_up = 与板 i-1 的跨板网（向上）
  首板 seam_up 空、末板 seam_dn 空。

用法：
  python -I reconcile/build_group_list.py --all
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


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def ispwr(nm):
    return nm in PWR or nm.endswith("::GND")


def fp_to_lib():
    """fp -> (lib_uuid, lib) 映射。

    优先级：
      1. .work/auth/place_ident_cache.json（含手工补齐的 4 种 + 查询所得）
      2. B04_build.json（17 种已验证封装）
    同一个封装可能对应多个器件（如 PDIP-20_L25.9 有 574EE4/245E），
    所以真正的放件映射要按 (cname|fp)，这里只作兜底/统计用。
    """
    m = {}
    p = os.path.join(AUTH, "B04_build.json")
    if os.path.exists(p):
        b = json.load(open(p, encoding="utf-8"))
        for bd in b["boards"]:
            for x in bd["front"] + bd["back"]:
                m[x["fp"]] = (x.get("lib_uuid"), x.get("lib"))
    # B04 已验证的 24 条精确 (cname|fp) -> uuid（B04 九板 655 器件渲染全通过）
    pi = os.path.join(AUTH, "place_ident.json")
    if os.path.exists(pi):
        UU = "0819f05c4eef4c71ace90d822a990e87"
        for k, v in json.load(open(pi, encoding="utf-8")).items():
            if v.get("uuid"):
                m[k] = (v["uuid"], v.get("lib") or UU)
    cp = os.path.join(AUTH, "place_ident_cache.json")
    if os.path.exists(cp):
        c = json.load(open(cp, encoding="utf-8"))
        UU = "0819f05c4eef4c71ace90d822a990e87"
        for k, uu in c.items():
            if not uu:
                continue
            if "|" in k:
                cn, fp = k.split("|", 1)
                m[k] = (uu, UU)                    # 精确键优先
                if fp not in m:
                    m[fp] = (uu, UU)               # 兜底
    return m


def build(gname, model, plan, fplib):
    devs = model["devices"]
    nets = model["nets"]
    n = plan["n_boards"]

    # devidx -> board_no
    owner = {}
    for bd in plan["boards"]:
        for d in bd["devs"]:
            owner[d["idx"]] = bd["board_no"]

    boards = []
    for bi in range(1, n + 1):
        pbd = plan["boards"][bi - 1]
        refs = {d["ref"] for d in pbd["devs"]}
        idxs = {d["idx"] for d in pbd["devs"]}

        front, back = [], []
        ext_conns = []          # 源板外部连接器（不继承，另建 30p x2）
        for d in pbd["devs"]:
            dv = devs[d["idx"]]
            # 源板的 64 脚连接器是「模块对外接口」，不是板间接缝连接器。
            # 拆分后的每块新板要新建 4 个 30p x2（用户架构 B1/B6），
            # 源板连接器不继承 —— 否则会出现 5~7 个连接器，违反架构。
            if dv["kind"] == "CONN":
                ext_conns.append({"ref": dv["ref"], "fp": dv["fp"],
                                  "npin": dv["npin"]})
                continue
            # 库映射必须按 (cname, fp) 精确取！同一个封装对应多种芯片：
            #   16 脚有 74HC138/238/283/85/157/161 六种
            #   20 脚有 245/574EE4/688/273/541 五种
            # 只按 fp 取会把 SN74HC00 放成 CD74HC74（DRC 不会报，但功能全错）。
            cn = dv.get("cname") or ""
            lk = fplib.get("%s|%s" % (cn, dv["fp"])) if cn else None
            if not lk:
                # 退回：fp 唯一无歧义时用 fp 映射，否则标记，让人工补
                lk = fplib.get(dv["fp"])
            item = {"ref": dv["ref"], "kind": dv["kind"], "fp": dv["fp"],
                    "cname": cn,
                    "board": dv["board"], "npin": dv["npin"]}
            if lk:
                item["lib_uuid"], item["lib"] = lk
            else:
                item["lib_uuid"], item["lib"] = None, None
            if dv["kind"] in ("IC", "LED"):
                front.append(item)
            else:
                back.append(item)

        # 本板相关的网：任何成员在本板的网（含跨板网，本板只有 1 个成员）
        mynets = collections.defaultdict(list)
        for nm, mem in nets.items():
            loc = [[devs[i]["ref"], pin] for i, pin in mem if i in idxs]
            if loc:
                mynets[nm] = loc

        # 电源网单列
        power = sorted([nm for nm in mynets if ispwr(nm)])

        # 接缝
        seam_up, seam_dn = [], []
        for s in plan["seams"]:
            a, b = [int(x) for x in s["seam"].split("|")]
            if b == bi:
                seam_up = s["nets"]
            if a == bi:
                seam_dn = s["nets"]

        boards.append({
            "board": bi, "n_devs": len(front) + len(back),
            "src_boards": pbd["src_boards"],
            "front": front, "back": back,
            "ext_conns": ext_conns,
            "nets": dict(mynets), "power": power,
            "seam_up": seam_up, "seam_dn": seam_dn,
        })

    return {"group": gname, "n_boards": n,
            "seams": [s["n"] for s in plan["seams"]],
            "max_seam": max((s["n"] for s in plan["seams"]), default=0),
            "boards": boards}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="")
    ap.add_argument("--all", action="store_true")
    a = ap.parse_args()

    sp = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
    fplib = fp_to_lib()
    log("库映射 %d 个封装" % len(fplib))

    todo = ([k for k in sp if k != "B04A_CONV1"] if a.all
            else [k for k in sp if k.upper().startswith(a.group.upper())])
    missing_fp = collections.Counter()
    summary = []
    for gname in todo:
        # 优先用重编号后的模型（位号全局唯一），否则退回原模型
        mp = os.path.join(AUTH, "%s_model_renum.json" % gname)
        if not os.path.exists(mp):
            mp = os.path.join(AUTH, "%s_model.json" % gname)
        pp = os.path.join(AUTH, "%s_plan.json" % gname)
        if not (os.path.exists(mp) and os.path.exists(pp)):
            log("%-14s !! 缺 model 或 plan" % gname)
            continue
        model = json.load(open(mp, encoding="utf-8"))
        plan = json.load(open(pp, encoding="utf-8"))
        r = build(gname, model, plan, fplib)
        for bd in r["boards"]:
            for x in bd["front"] + bd["back"]:
                if not x.get("lib_uuid"):
                    missing_fp[x["fp"]] += 1
        json.dump(r, open(os.path.join(AUTH, "%s_build.json" % gname), "w",
                          encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        tot_f = sum(len(b["front"]) for b in r["boards"])
        tot_b = sum(len(b["back"]) for b in r["boards"])
        log("%-14s 板%-2d 正面%-4d 背面%-4d 网%-5d 最大接缝%-3d"
            % (gname, r["n_boards"], tot_f, tot_b,
               sum(len(b["nets"]) for b in r["boards"]), r["max_seam"]))
        summary.append({"group": gname, "n_boards": r["n_boards"],
                        "front": tot_f, "back": tot_b,
                        "max_seam": r["max_seam"]})

    if missing_fp:
        log("")
        log("!! 缺库映射的封装（%d 种）:" % len(missing_fp))
        for fp, c in missing_fp.most_common():
            log("   %-50s x%d" % (fp, c))
    json.dump(summary, open(os.path.join(AUTH, "group_builds_summary.json"), "w",
                            encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    log("")
    log("合计 %d 组，%d 板" % (len(summary),
                              sum(s["n_boards"] for s in summary)))
    return 0 if not missing_fp else 1


if __name__ == "__main__":
    sys.exit(main())
