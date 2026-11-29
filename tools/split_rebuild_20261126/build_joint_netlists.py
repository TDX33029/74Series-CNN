#!/usr/bin/env python3
"""把 10 个模块的合并原理图网表，与模块外 10 块原板拼成**整机联合网表集**。

用途：用与 golden 完全相同的 DUT 生成器 + 16 向量基准，验证
「我合并出来的 10 张完整原理图」在系统级是否功能等价。

关键设计：
  1. 我的交付物 `out_sch/<组>_FULL.net` 是 Protel2，但只有 DESIGNATOR/FOOTPRINT
     两列，**没有 PARTTYPE**。DUT 生成器靠 PARTTYPE 字符串匹配型号
     （`logic_class()` 找 74HC161/74HC283/... 等 token），所以必须补回型号。
     型号唯一可信来源 = golden 47 板导出网表的 PARTTYPE，按**位号**回填
     （实测 631/631 全部命中，见 --check-refs）。
  2. 位号改名：合并图为了消除跨源板重号，把重复位号加了 `_2/_3` 后缀。
     回填型号时必须先按 refmap 还原成原位号，再从 golden 取名。
     否则 `R31085_4` 这种找不到型号。
  3. 板名：合并图是一个模块一张图，用 `<组>_FULL` 作板名。
     与 golden 的多板命名不同，但 `merge_boards.net_key()` 对**非 $ 网**
     一律按 `G::<name>` 全局合并（同名即同网），所以板名不影响跨板连通性。

用法：
  python -I build_joint_netlists.py --check-refs   # 只核型号回填覆盖率
  python -I build_joint_netlists.py               # 生成 boards/
"""
from __future__ import annotations

import argparse
import csv
import glob
import json
import os
import re
import sys
from collections import Counter

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
PROJ = os.path.dirname(os.path.dirname(HERE))   # 74Series-CNN
GOLDEN = os.path.join(PROJ, "Simulation", "final_sim_20261121", "eda_export", "boards")
OUT_SCH = os.path.join(HERE, "out_sch")
WORK = os.path.join(HERE, ".work", "joint_sim2")
BOARDS = os.path.join(WORK, "eda_export", "boards")

# 我的 10 个模块（合并图的组名）
MODULES = ["B04", "B05A_POOL1", "B06A_CONV2", "B07A_POOL2", "B08A_FC1",
           "B09A_FC2", "B10A_ARGMAX", "B11A_BUSFAB", "B12A_HOSTIO", "B13A_LUT"]

# 模块外的原板（不属于任何待合并模块，直接沿用 golden 导出）
EXTERNAL = (["B01_SUPERVISOR", "B02_TIMING"]
            + ["B03-%d_MEMORY" % i for i in range(1, 9)])


def log(s):
    try:
        print(s, flush=True)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"), flush=True)


def parse_protel2(path):
    """返回 (comps{ref:(parttype,fp)}, nets{name:[(ref,pin)]})."""
    text = open(path, encoding="utf-8", errors="replace").read().replace("\r\n", "\n")
    lines = text.split("\n")
    comps = {}
    nets = {}
    i, n = 0, len(lines)
    while i < n:
        s = lines[i].strip()
        if s == "[":
            rec = {}
            j = i + 1
            while j < n and lines[j].strip() != "]":
                key = lines[j].strip()
                val = lines[j + 1].strip() if j + 1 < n else ""
                if key in ("DESIGNATOR", "PARTTYPE", "FOOTPRINT") and key not in rec:
                    rec[key] = val
                j += 2
            ref = rec.get("DESIGNATOR", "")
            if ref:
                comps[ref] = (rec.get("PARTTYPE", ""), rec.get("FOOTPRINT", ""))
            i = j + 1
        elif s == "(":
            name = lines[i + 1].strip() if i + 1 < n else ""
            j = i + 2
            mem = []
            while j < n and lines[j].strip() != ")":
                tok = lines[j].strip().split()
                if tok and "-" in tok[0]:
                    rp = tok[0]
                    k = rp.index("-")
                    mem.append((rp[:k], rp[k + 1:]))
                j += 1
            if name:
                nets.setdefault(name, []).extend(mem)
            i = j + 1
        else:
            i += 1
    return comps, nets


def golden_parttype_index():
    """ref -> parttype，从 golden 47 板导出网表建立（型号的唯一可信来源）。"""
    idx = {}
    for f in sorted(glob.glob(os.path.join(GOLDEN, "*.txt"))):
        c, _ = parse_protel2(f)
        for ref, (pt, fp) in c.items():
            idx.setdefault(ref, pt)
    return idx


def parse_full_net(path):
    """解析 merge_sch.py 产出的简化 Protel2（器件段只有 ref + footprint）。

    ⚠ 必须显式找 `(` 再取**下一行**当网名。早前用「cur is None 就当前行是网名」
    的写法，文件开头的空行把 cur 置成 `""`，于是**每个模块的第一个网整块被记到
    空名网下**，写文件时因空名被丢弃。POWER 集合的迭代顺序让它常常正好是
    `+5V`：实测 B12 的 `+5V` 全块消失，连带 31 个上拉电阻在 DUT 里消失
    （golden 90 个 pull/series vs joint 59 个）。
    """
    text = open(path, encoding="utf-8").read().replace("\r\n", "\n")
    i = text.index("\n(\n")
    dev_txt, net_txt = text[:i], text[i:]
    devs = []
    for l in dev_txt.split("\n"):
        if l.strip():
            a = l.split()
            devs.append((a[0], a[1] if len(a) > 1 else ""))
    lines = net_txt.split("\n")
    nets = {}
    n = len(lines)
    i = 0
    while i < n:
        if lines[i].strip() != "(":
            i += 1
            continue
        i += 1
        if i >= n:
            break
        name = lines[i].strip()
        i += 1
        mem = []
        while i < n and lines[i].strip() != ")":
            s = lines[i].strip()
            if s:
                a = s.split()
                if len(a) >= 2:
                    mem.append((a[0], a[1]))
            i += 1
        i += 1
        if name:
            nets.setdefault(name, []).extend(mem)
    return devs, nets


def build(check_only=False):
    os.makedirs(BOARDS, exist_ok=True)
    pt_idx = golden_parttype_index()
    fp_of_golden = {}
    for f in sorted(glob.glob(os.path.join(GOLDEN, "*.txt"))):
        c, _ = parse_protel2(f)
        for ref, (pt, fp) in c.items():
            fp_of_golden.setdefault(ref, fp)
    log("golden 型号索引: %d 个位号" % len(pt_idx))

    # ---- 模块外板：原样复制 ----
    if not check_only:
        for b in EXTERNAL:
            src = os.path.join(GOLDEN, b + ".txt")
            dst = os.path.join(BOARDS, b + ".txt")
            open(dst, "w", encoding="utf-8", newline="\n").write(
                open(src, encoding="utf-8", errors="replace").read())
    log("模块外板 %d 块：%s" % (len(EXTERNAL), "、".join(EXTERNAL)))

    total_dev = 0
    total_miss = 0
    report = []
    for g in MODULES:
        netp = os.path.join(OUT_SCH, "%s_FULL.net" % g)
        mapp = os.path.join(OUT_SCH, "%s_refmap.csv" % g)
        if not os.path.exists(netp):
            log("!! 缺 %s" % netp)
            return 1
        devs, nets = parse_full_net(netp)

        # 新位号 -> 原位号
        orig = {}
        if os.path.exists(mapp):
            for r in csv.DictReader(open(mapp, encoding="utf-8")):
                orig[r["new_ref"]] = r["orig_ref"]

        miss = []
        rows = []
        for ref, fp in devs:
            o = orig.get(ref, ref)
            pt = pt_idx.get(o) or pt_idx.get(ref) or ""
            if not pt:
                # 按封装兜底：DUT 生成器按 PARTTYPE 做 logic_class() 匹配，
                # LED/Q/R/连接器都会被 skip，型号只要**不误判成逻辑件**即可。
                # B04 的 LED 在 11-28 重拆时被重命名成 LED21002 这类数字位号，
                # golden 里查不到（golden 用的是 LED_DATA5 这种具名位号），
                # 但 LED 不进 DUT，用封装名当型号是安全且可追溯的。
                pt = fp
                miss.append((ref, o, fp))
            rows.append((ref, pt or fp, fp))
        total_dev += len(devs)
        total_miss += len(miss)

        if not check_only:
            out = []
            for ref, pt, fp in rows:
                out.append("[")
                out.append("DESIGNATOR")
                out.append(ref)
                out.append("FOOTPRINT")
                out.append(fp)
                out.append("PARTTYPE")
                out.append(pt)
                out.append("]")
            out.append("")
            for name, mem in nets.items():
                if not mem:
                    continue   # 空网不写（与 EDA 导出一致）
                out.append("(")
                out.append(name)
                for r, p in mem:
                    out.append("%s-%s" % (r, p))
                out.append(")")
            dst = os.path.join(BOARDS, "%s_FULL.txt" % g)
            open(dst, "w", encoding="utf-8", newline="\n").write("\n".join(out) + "\n")

        report.append((g, len(devs), len(nets), len(miss), miss[:4]))
        log("%-14s 器件%5d 网络%5d  型号缺失%3d %s"
            % (g, len(devs), len(nets), len(miss), miss[:3] if miss else ""))

    log("")
    log("合计器件 %d，型号缺失 %d" % (total_dev, total_miss))
    if check_only:
        return 0 if total_miss == 0 else 1
    # 板数统计
    files = sorted(os.listdir(BOARDS))
    log("boards/ 共 %d 个网表" % len(files))
    return 0 if total_miss == 0 else 1


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--check-refs", action="store_true")
    a = ap.parse_args()
    return build(check_only=a.check_refs)


if __name__ == "__main__":
    sys.exit(main())
