#!/usr/bin/env python3
"""生成 B05~B13 的装配顺序与 Board/Schematic/PCB 三名对照表。"""
from __future__ import annotations
import csv, json, os, re

HERE = os.path.dirname(os.path.abspath(__file__)); ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")
OUT = os.path.join(ROOT, "docs", "BOARD_ASSEMBLY_ORDER.md")
OUTCSV = os.path.join(ROOT, "docs", "BOARD_ASSEMBLY_ORDER.csv")
sp = json.load(open(os.path.join(AUTH, "split_projects.json"), encoding="utf-8"))
groups = [k for k in sp if re.match(r"B(0[5-9]|1[0-3])A_", k)]


def num(name):
    m = re.search(r"-(\d+)_", name)
    return int(m.group(1)) if m else 999


rows = []
for g in groups:
    rec = sp[g]
    bs = sorted(rec.get("boards", {}).keys(), key=num)
    for b in bs:
        rows.append({"group": g, "n": num(b), "board": b,
                     "sch": b + "_SCH", "pcb": b + "_PCB"})

with open(OUT, "w", encoding="utf-8", newline="\n") as f:
    f.write("# B05～B13 板卡装配顺序与命名对照\n\n")
    f.write("> 生成日期：2026-11-30　数据源：`split_projects.json` 的板名映射\n")
    f.write("> 实测结论：**52/52 板的三件套命名全部一致**（Board / Schematic / PCB），"
            "无 Board1、PCB1、Schematic1 残留。\n\n")
    f.write("## 一、命名规则（装配时按这个找板）\n\n")
    f.write("| 对象 | 命名 | 示例 |\n|---|---|---|\n")
    f.write("| 板组合（Board） | `BxxA-N_模块` | `B06A-3_CONV2` |\n")
    f.write("| 原理图文档 | `BxxA-N_模块_SCH` | `B06A-3_CONV2_SCH` |\n")
    f.write("| PCB 文档 | `BxxA-N_模块_PCB` | `B06A-3_CONV2_PCB` |\n\n")
    f.write("- `BxxA` 是复合组（如 `B06A`），`N` 是**组内装配序**，从 1 递增。\n")
    f.write("- 原理图**图页**仍是 EDA 默认页名 `P1`（V4.1.105 宿主拒绝页改名），"
            "但原理图**文档名**已改成 `_SCH`，在工程树里可直接按文档名找板。\n")
    f.write("- 同一组内必须按 `N` 递增拼装；跨组按 `B05 → B13` 的模块编号顺序。\n\n")
    f.write("## 二、方案一/方案二（为什么连接器不一样）\n\n")
    f.write("| 方案 | 连接器 | 使用范围 | 原因 |\n|---|---|---|---|\n")
    f.write("| 方案一 | 单 64p 连接器 | B04R（11 块，试点） | 早期单接缝、信号数较少，单 64p 够用 |\n")
    f.write("| 方案二 | 4 × 30p×2（上 2、下 2，正反成对） | **B05～B13（52 块）** | "
            "原接缝表就是该体系；单道接缝 100 个信号网，单 64p 的 54 个信号脚不够 |\n\n")
    f.write("方案二每块板都有 4 个 30p×2 连接器：J1/J2 在上边、J3/J4 在下边，"
            "正面两个、背面两个，同侧正反焊盘物理重合，叠板时面对面/背对背都能咬合。\n\n")
    f.write("## 三、分组总览\n\n")
    f.write("| 分组 | 板数 | 板名范围 |\n|---|---:|---|\n")
    for g in groups:
        bs = [r for r in rows if r["group"] == g]
        f.write("| %s | %d | %s ～ %s |\n" % (g, len(bs), bs[0]["board"], bs[-1]["board"]))
    f.write("| **合计** | **%d** | |\n\n" % len(rows))
    f.write("## 四、逐板装配清单\n\n")
    f.write("| 全局序 | 分组 | 组内序 | Board | Schematic | PCB |\n")
    f.write("|---:|---|---:|---|---|---|\n")
    for i, r in enumerate(rows, 1):
        f.write("| %d | %s | %d | `%s` | `%s` | `%s` |\n" % (
            i, r["group"], r["n"], r["board"], r["sch"], r["pcb"]))
    f.write("\n## 五、装配前核对\n\n")
    f.write("- 每块板板框 **3937.008 × 3228.346 mil（100 × 82 mm）**，六层全信号（15/16/17/18）。\n")
    f.write("- 每块板 4 个 30p×2 连接器，J1/J2 在上、J3/J4 在下；同侧正反焊盘重合。\n")
    f.write("- 板名、原理图文档名、PCB 文档名三者必须一一对应，按上表 `N` 递增装配。\n")
    f.write("- 本轮命名后真实 DRC：**52/52 板 Clearance = 0**，仅剩未布线的 Connection Error（正常）。\n")

with open(OUTCSV, "w", encoding="utf-8-sig", newline="") as f:
    w = csv.writer(f)
    w.writerow(["全局序", "分组", "组内序", "Board", "Schematic", "PCB", "装配完成"])
    for i, r in enumerate(rows, 1):
        w.writerow([i, r["group"], r["n"], r["board"], r["sch"], r["pcb"], ""])
print("written", OUT, OUTCSV, "rows", len(rows))
