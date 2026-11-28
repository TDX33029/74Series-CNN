#!/usr/bin/env python3
"""把 composition 里的匿名网（`$...`）重命名为可标注的普通网名。

背景：
  `sch compose --connection-mode net-labels` 拒绝给匿名网（`$` 前缀）加
  label/port：`anonymous net $2N2742 cannot carry a label or port`。
  但 V3 网表里这些匿名网全部是 2-3 脚的纯板内小网（无跨板语义），
  因此可以安全地改成一个稳定、可读、板内唯一的具名网，用 net label 连接，
  不需要为它们生成真实导线。

命名规则：
  `$2N2742`            -> `N_2N2742`
  `$<already_ok>`      -> `N_<already_ok>`
  去掉 `$` 并把非字母数字替换成 `_`，再加 `N_` 前缀（不带 `$`，合法可标注）。
  重命名后必须仍然板内唯一；冲突时追加 `_2`、`_3`…

同步范围（三处必须一致，否则 compose 报 net 不一致）：
  1. connectivity.nets[].name
  2. modules[].placements[].pins[].net
  3. modules[].flags[].net 与 flags[].anchor.net

用法：
  python -I -m reconcile.rename_anon_nets
输入：  v3_compositions_ready/<board>.json
输出：  v3_compositions_named/<board>.json
"""
from __future__ import annotations

import glob
import json
import os
import re

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
IN = os.path.join(ROOT, "v3_compositions_ready")
OUT = os.path.join(ROOT, "v3_compositions_named")


def safe_name(net, used):
    core = re.sub(r"[^A-Za-z0-9_]", "_", net.lstrip("$"))
    base = "N_" + core
    name = base
    i = 2
    while name in used:
        name = "%s_%d" % (base, i)
        i += 1
    used.add(name)
    return name


def main():
    os.makedirs(OUT, exist_ok=True)
    files = []
    for p in sorted(glob.glob(os.path.join(IN, "*.json"))):
        base = os.path.basename(p)
        if base.startswith("_") or os.path.getsize(p) == 0:
            continue
        try:
            with open(p, encoding="utf-8") as f:
                json.load(f)
        except Exception:
            continue
        files.append(p)

    grand = 0
    for path in files:
        board = os.path.basename(path)[:-5]
        doc = json.load(open(path, encoding="utf-8"))
        conn = doc["connectivity"]

        used = {n["name"] for n in conn["nets"] if not n["name"].startswith("$")}
        mapping = {}
        for n in conn["nets"]:
            if n["name"].startswith("$"):
                mapping[n["name"]] = safe_name(n["name"], used)

        if mapping:
            for n in conn["nets"]:
                if n["name"] in mapping:
                    n["name"] = mapping[n["name"]]
            for mod in doc["modules"]:
                for pl in mod["placements"]:
                    for pin in pl.get("pins") or []:
                        if pin.get("net") in mapping:
                            pin["net"] = mapping[pin["net"]]
                for fl in mod["flags"]:
                    if fl.get("net") in mapping:
                        fl["net"] = mapping[fl["net"]]
                    anc = fl.get("anchor") or {}
                    if anc.get("net") in mapping:
                        anc["net"] = mapping[anc["net"]]
            for c in conn["connections"]:
                # connections 用 netId，不需要改名
                pass

        json.dump(doc, open(os.path.join(OUT, board + ".json"), "w",
                            encoding="utf-8", newline="\n"), ensure_ascii=False)
        grand += len(mapping)
        print("  %-22s renamed=%3d  sample=%s"
              % (board, len(mapping),
                 next(iter(mapping.items())) if mapping else "-"))

    print("\n共 %d 块板，重命名 %d 个匿名网" % (len(files), grand))


if __name__ == "__main__":
    main()
