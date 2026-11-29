#!/usr/bin/env python3
"""把一个模块的所有源板合并成**一张完整原理图**的交付物。

为什么用 model.json 而不是 build.json：
  `*_model.json` 是**源板**的完整模型（devices / dev_pins / nets），
  一个模块的全部器件与全部网络都在里面，且未经拆板切割。
  `*_build.json` 是**拆板后**的产物（每块板只有自己的子集 + 接缝），
  用它合并会丢跨板连接。合并原理图必须用 model.json。

位号消歧（合并成一张图的硬前提）：
  源板之间位号会重（B09 最多 129 个）。同一张原理图上位号必须唯一，
  所以重复的位号按**源板顺序**加后缀：第一个保持原名，后续加 `_2`、`_3`…
  规则保守且可追溯：
    - **只改位号，不动任何网络连接**（改名时同步更新网表引用）
    - 映射表落盘 `<组>_refmap.csv`，可人工复核
    - 第一次出现的保持原样 → 与源板图上看到的一致

输出四件（不碰 EDA，可离线核对）：
  <组>_FULL.net         Protel2 网表：器件 + 网络，唯一事实来源
  <组>_FULL_parts.csv   器件清单：ref / 器件名 / 封装 / 引脚数 / 源板 / lib uuid
  <组>_refmap.csv       位号消歧映射（原ref / 新ref / 源板）
  <组>_FULL_SPEC.md     给下一个模型的重绘说明书（含自检与校验和）

用法：
  python -I reconcile/merge_sch.py --group B05 --outdir out_sch
  python -I reconcile/merge_sch.py --all --outdir out_sch
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import re
import sys
from collections import Counter, defaultdict

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
AUTH = os.path.join(ROOT, ".work", "auth")

POWER = {"GND", "+5V", "+VLED"}


def log(s):
    try:
        print(s, flush=True)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"), flush=True)


def load(p):
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def sha(p):
    h = hashlib.sha256()
    with open(p, "rb") as f:
        for c in iter(lambda: f.read(1 << 20), b""):
            h.update(c)
    return h.hexdigest()[:16]


def build_group(gname, outdir):
    mp = os.path.join(AUTH, "%s_model.json" % gname)
    if not os.path.exists(mp):
        return None, "缺 %s" % os.path.basename(mp)
    m = load(mp)

    devices = m["devices"]
    dev_pins = m["dev_pins"]
    nets = m["nets"]
    boards_list = m.get("boards_list") or []

    if len(dev_pins) != len(devices):
        return None, "devices(%d) 与 dev_pins(%d) 数量不符" % (
            len(devices), len(dev_pins))

    # ---- 位号消歧：按 devices 顺序，重复的加 _2/_3… ----
    # devices 的顺序天然按源板聚合（board 字段），所以第一次出现的那块板保留原名。
    seen = Counter()
    new_ref = []           # 与 devices 同长，下标对应
    refmap = []            # (原ref, 新ref, 源板, 是否改名)
    for d in devices:
        r = d["ref"]
        seen[r] += 1
        nr = r if seen[r] == 1 else "%s_%d" % (r, seen[r])
        new_ref.append(nr)
        refmap.append((r, nr, d.get("board", ""), nr != r))

    n_renamed = sum(1 for x in refmap if x[3])
    dup_groups = sum(1 for r, c in Counter(d["ref"] for d in devices).items() if c > 1)

    # ---- 网络：把 [idx, pin] 还原成 新ref+pin ----
    # ⚠ `$` 匿名网必须按源板隔离（AGENTS.md K2 同一类坑）。
    # model.json 里的匿名网名已经带上了源板前缀，形如 `B06-1_CONV2::$5N8047`。
    # 这些名字**只在单块源板内有意义**：不同源板的 `$5N8047` 是**两个无关的点**，
    # 合并成一张图时若直接当全局名用，会把 287 组 / 726 个网络错误短接。
    # 处置：把前缀里的板名换成该板的**短代号**，保持唯一且可读：
    #   B06-1_CONV2::$5N8047  ->  B06_1::$5N8047
    # 非 `$` 网（层级名、电源名、具名信号）保持原样——它们本来就是跨板同名同网。
    def qualify(net):
        if "::" not in net:
            return net
        board, bare = net.split("::", 1)
        if not bare.startswith("$"):
            return net          # 非匿名：原名全局有效
        # 板代号前置，但**整体以 `$` 开头**：这样下游 `merge_boards.py`
        # 的 `net_key()`（判据 `name.startswith("$")`）仍会把它当板内网，
        # 不会裹上 `G::` 变成全局网。
        short = re.sub(r"[^A-Za-z0-9]", "_", board)
        return "$%s__%s" % (short, bare[1:])

    net_map = {}
    for net, pins in nets.items():
        members = []
        for idx, pin in pins:
            if not isinstance(idx, int) or idx >= len(devices):
                return None, "网络 %s 里有非法器件下标 %r" % (net, idx)
            members.append((new_ref[idx], str(pin)))
        seen_p = set()
        uniq = []
        for rp in members:
            if rp not in seen_p:
                seen_p.add(rp)
                uniq.append(rp)
        key = qualify(net)
        if key in net_map:
            # 同键合并（正常情况下板内匿名网名唯一，不该发生）
            have = set(net_map[key])
            net_map[key].extend(rp for rp in uniq if rp not in have)
        else:
            net_map[key] = uniq

    # ---- 补回「dev_pins 声明了、nets 里却没有」的单成员网 ----
    # 实测：B04 的 model.json 是**旧提取器**产物，用了 `len(mem) >= 2` 过滤，
    # 于是只有 1 个成员的网络被整条丢掉（AGENTS.md K2 那个坑）。铁证：
    #   B04 单引脚网 0 个，而 B05=32 / B06=57 / B08=70 —— 同批数据不该差这么多。
    # 丢掉的两个网名是 `/B04_S07_CONV1/C1_IC0`（U7017.14）和
    # `/B04_S07_CONV1/C1_MEM_STAT_NWE`（U7148.16），都是**图纸层级命名网**，
    # 语义上是要打网络标签跨图连接的。静默丢弃 = 悄悄改连接。
    # 处置：按 dev_pins 的声明原样补成单成员网，不改任何已有连接、不臆造对象。
    repaired = []
    for i, dp in enumerate(dev_pins):
        if not dp:
            continue
        for pin, netname in dp.items():
            key = qualify(netname)
            if key in net_map:
                continue
            net_map[key] = [(new_ref[i], str(pin))]
            repaired.append((new_ref[i], str(pin), key))

    # ---- 自检 ----
    in_net = defaultdict(set)
    for net, mem in net_map.items():
        for ref, pin in mem:
            in_net[ref].add(pin)

    orphan = []
    for i, d in enumerate(devices):
        dp = dev_pins[i] or {}
        miss = [p for p in dp if p not in in_net.get(new_ref[i], set())]
        if miss:
            orphan.append((new_ref[i], len(miss), miss[:4]))

    single = [(n, mem[0]) for n, mem in net_map.items()
              if len(mem) == 1 and n not in POWER]
    pwr = {n: len(net_map.get(n, [])) for n in POWER if n in net_map}

    # 消歧后必须真的唯一
    assert len(set(new_ref)) == len(new_ref), "消歧后仍有重复位号"

    # ---- 写 Protel2 网表 ----
    netpath = os.path.join(outdir, "%s_FULL.net" % gname)
    lines = []
    for i, d in enumerate(devices):
        fp = (d.get("fp") or d.get("dev") or "").replace(" ", "_")
        lines.append("%-14s %s" % (new_ref[i], fp))
    lines.append("")
    order = [n for n in POWER if n in net_map]
    order += sorted(n for n in net_map if n not in POWER)
    for net in order:
        mem = net_map[net]
        if not mem:
            continue
        lines.append("(")
        lines.append(net)
        for ref, pin in mem:
            lines.append("%-14s %s" % (ref, pin))
        lines.append(")")
    with open(netpath, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines) + "\n")

    # ---- 器件清单 CSV ----
    csvpath = os.path.join(outdir, "%s_FULL_parts.csv" % gname)
    with open(csvpath, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["ref", "orig_ref", "renamed", "kind", "footprint",
                    "device_name", "npin", "src_board", "lib_uuid", "lib",
                    "connected_pins", "unconnected_pins"])
        for i, d in enumerate(devices):
            dp = dev_pins[i] or {}
            conn = in_net.get(new_ref[i], set())
            unc = [p for p in dp if p not in conn]
            # npin = **封装总引脚数**（d["npin"]，如 DIP-14=14）；
            # 不要写 len(dp) —— dev_pins 只记录实际有信号连接的引脚。
            w.writerow([new_ref[i], d["ref"], "Y" if new_ref[i] != d["ref"] else "",
                        d.get("kind", ""), d.get("fp") or d.get("dev", ""),
                        d.get("name", ""), d.get("npin") or len(dp),
                        d.get("board", ""),
                        d.get("lib_uuid", ""), d.get("lib", ""),
                        len(conn), len(unc)])

    # ---- 位号映射 CSV ----
    mapath = os.path.join(outdir, "%s_refmap.csv" % gname)
    with open(mapath, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["orig_ref", "new_ref", "src_board", "renamed"])
        for row in refmap:
            w.writerow([row[0], row[1], row[2], "Y" if row[3] else ""])

    # ---- 重绘说明书 ----
    specpath = os.path.join(outdir, "%s_FULL_SPEC.md" % gname)
    n_dev = len(devices)
    n_net = len(net_map)
    n_pin = sum(len(v) for v in net_map.values())
    kinds = Counter(d.get("kind", "?") for d in devices)
    fp_count = Counter((d.get("fp") or d.get("dev") or "?") for d in devices)

    spec = []
    A = spec.append
    A("# %s 合并原理图 —— 重绘说明书" % gname)
    A("")
    A("> 由 `reconcile/merge_sch.py` 从 `.work/auth/%s_model.json` 生成。" % gname)
    A("> 数据源是**源板完整模型**（拆板前的原始网表），不是拆板后的 build.json。")
    A("")
    A("## 一、规模")
    A("")
    A("| 项 | 值 |")
    A("|---|---:|")
    A("| 器件总数 | %d |" % n_dev)
    A("| 网络总数 | %d |" % n_net)
    A("| 网络引脚连接数 | %d |" % n_pin)
    A("| 源板 | %d 块：%s |" % (len(boards_list), "、".join(boards_list)))
    A("| 位号重复组 | %d 组，已消歧 %d 个 |" % (dup_groups, n_renamed))
    if repaired:
        A("| 补回的单成员网 | %d 条（旧提取器 K2 偏差） |" % len(repaired))
        A("")
        A("补回的网（`dev_pins` 声明了、`nets` 里缺失，已从原始网表确认是单成员网）：")
        A("")
        A("| 网名 | 成员 |")
        A("|---|---|")
        for r, p, nn in repaired:
            A("| `%s` | `%s.%s` |" % (nn, r, p))
    A("")
    A("器件类型分布：" + "、".join("%s %d" % (k, v) for k, v in kinds.most_common()))
    A("")
    A("## 二、交付文件")
    A("")
    A("| 文件 | 用途 | sha256[:16] |")
    A("|---|---|---|")
    A("| `%s_FULL.net` | Protel2 网表，器件与连接的**唯一事实来源** | `%s` |"
      % (gname, sha(netpath)))
    A("| `%s_FULL_parts.csv` | 逐器件清单（新位号/原尾号/封装/引脚数/是否全连） | `%s` |"
      % (gname, sha(csvpath)))
    A("| `%s_refmap.csv` | 位号消歧映射（可人工复核） | `%s` |"
      % (gname, sha(mapath)))
    A("")
    A("## 三、位号消歧说明（重要）")
    A("")
    A("源板的位号在模块内不唯一（不同源板各自从 1 开始编号），"
      "合并成一张原理图必须唯一。规则：")
    A("")
    A("- 按源板顺序，**首次出现保持原名**，后续出现加 `_2`、`_3`…")
    A("- **只改位号，不改任何网络连接**；网表里已同步用新位号")
    A("- 全部映射见 `%s_refmap.csv`" % gname)
    A("")
    if n_renamed:
        A("被改名的位号（前 20 个）：")
        A("")
        A("| 原位号 | 新位号 | 源板 |")
        A("|---|---|---|")
        for o, n2, b, ch in refmap:
            if ch:
                A("| `%s` | `%s` | %s |" % (o, n2, b))
                if sum(1 for x in refmap[:refmap.index((o, n2, b, ch))] if x[3]) >= 19:
                    break
        A("")
    A("## 四、自检结果")
    A("")
    A("| 检查 | 计数 | 样例 |")
    A("|---|---:|---|")
    A("| 器件引脚未连网络 | %d | `%s` |" % (len(orphan), str(orphan[:4])[:110]))
    A("| 单引脚网络(非电源) | %d | `%s` |" % (len(single), str(single[:4])[:110]))
    A("| 消歧后重号 | 0 | （已断言） |")
    A("")
    A("电源网络成员数：" + "、".join("%s=%d" % (k, v) for k, v in pwr.items()))
    A("")
    A("## 五、重绘要求（给下一个模型）")
    A("")
    A("1. **不要改动网表**。`%s_FULL.net` 是唯一事实来源；重绘只是视觉呈现。" % gname)
    A("2. 每个器件必须有：位号 = CSV 的 `ref`（**用新位号，不是 orig_ref**）、"
      "封装 = CSV 的 `footprint`、引脚数 = CSV 的 `npin`。")
    A("3. 按网络逐个连；同名即同网。电源网络 %s 用电源符号，不要画线。"
      % "/".join(sorted(POWER)))
    A("4. 重绘后必须逐引脚比对：**每个网络的成员集合必须与网表完全一致**。")
    A("5. `unconnected_pins > 0` 的器件表示有引脚悬空，这是源设计如此，不要臆造连接。")
    A("6. 验收：`python -I reconcile/accept_merged_sch.py --group %s`" % gname)
    A("")
    A("## 六、封装使用统计（便于准备符号库）")
    A("")
    A("| 封装 | 数量 |")
    A("|---|---:|")
    for fp, c in fp_count.most_common(50):
        A("| `%s` | %d |" % (fp, c))
    if len(fp_count) > 50:
        A("")
        A("（另有 %d 种封装未列出，详见 CSV）" % (len(fp_count) - 50))
    A("")
    with open(specpath, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(spec) + "\n")

    return {
        "group": gname,
        "devices": n_dev,
        "nets": n_net,
        "pin_conns": n_pin,
        "orphan_devs": len(orphan),
        "single_nets": len(single),
        "dup_groups": dup_groups,
        "renamed": n_renamed,
        "files": [netpath, csvpath, mapath, specpath],
    }, None


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--group", default="")
    ap.add_argument("--all", action="store_true")
    ap.add_argument("--outdir", default="out_sch")
    a = ap.parse_args()

    outdir = a.outdir if os.path.isabs(a.outdir) else os.path.join(ROOT, a.outdir)
    os.makedirs(outdir, exist_ok=True)

    allm = [f.split("_model.json")[0] for f in os.listdir(AUTH)
            if f.endswith("_model.json") and f.startswith("B") and "-" not in f]
    if a.all:
        groups = sorted(allm)
    elif a.group:
        groups = sorted(g for g in allm if g.upper().startswith(a.group.upper()))
    else:
        log("需要 --group 或 --all")
        return 2
    if not groups:
        log("没找到匹配的 model.json")
        return 2

    rows = []
    for g in groups:
        r, err = build_group(g, outdir)
        if err:
            log("%-16s FAIL  %s" % (g, err))
            continue
        rows.append(r)
        log("%-16s OK  器件%4d 网络%4d 引脚%5d | 重号组%3d 改名%3d | 悬空器件%3d 单引脚网%3d"
            % (g, r["devices"], r["nets"], r["pin_conns"],
               r["dup_groups"], r["renamed"],
               r["orphan_devs"], r["single_nets"]))

    idx = os.path.join(outdir, "INDEX.md")
    with open(idx, "w", encoding="utf-8", newline="\n") as f:
        f.write("# 合并原理图交付索引\n\n")
        f.write("| 模块 | 器件 | 网络 | 引脚连接 | 重号组 | 已改名 | 悬空器件 | 单引脚网 |\n")
        f.write("|---|---:|---:|---:|---:|---:|---:|---:|\n")
        for r in rows:
            f.write("| %s | %d | %d | %d | %d | %d | %d | %d |\n"
                    % (r["group"], r["devices"], r["nets"], r["pin_conns"],
                       r["dup_groups"], r["renamed"],
                       r["orphan_devs"], r["single_nets"]))
        f.write("\n每模块四件：`<组>_FULL.net`（网表）、`<组>_FULL_parts.csv`（器件清单）、"
                "`<组>_refmap.csv`（位号映射）、`<组>_FULL_SPEC.md`（重绘说明书）。\n")
        f.write("\n**位号消歧**：源板间位号重复，按源板顺序首次出现保持原名，"
                "后续加 `_2`/`_3`。只改位号，不改网络。\n")
    log("")
    log("输出目录: %s" % outdir)
    log("索引: %s" % idx)
    return 0


if __name__ == "__main__":
    sys.exit(main())
