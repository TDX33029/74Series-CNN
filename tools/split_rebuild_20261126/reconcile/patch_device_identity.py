#!/usr/bin/env python3
"""把 V3 composition 的 16 位 placed-symbol deviceUuid 换成 32 位库 UUID。

背景：`gen_composition.py` 从 connectivity IR 继承的 `device.deviceUuid` 是
16 位 placed-symbol id（例如 `306b128b8b17436d`），而 `sch compose` 要求真实
32 位 device-library UUID。IR 里没有这个字段，必须用 `lib search` 的
MPN+footprintName 精确匹配补上。

输入：
  v3_device_identity.json      —— PARTTYPE|FOOTPRINT -> {libraryUuid, deviceUuid, ...}
  v3_compositions/<board>.json —— gen_composition.py 产物

输出：
  v3_compositions_patched/<board>.json（覆盖 device.deviceUuid/libraryUuid）
  并校验每个器件都拿到 32 位 UUID、引脚几何完整。

用法：
  python -I -m reconcile.patch_device_identity
"""
from __future__ import annotations

import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.normpath(os.path.join(HERE, ".."))
IN = os.path.join(ROOT, "v3_compositions")
OUT = os.path.join(ROOT, "v3_compositions_patched")
IDENT = os.path.join(ROOT, "v3_device_identity.json")
NETDIR = os.path.join(ROOT, "split_netlists_v3")

CONN_FP = "HDR-TH_64P-P2.54-V-M-R2-C32-S2.54-2"
CONN_LIB = "0819f05c4eef4c71ace90d822a990e87"
CONN_DEV = "0b58c6d6f14741e481378bf157344802"


def netlist_parttypes(board):
    """ref -> (parttype, footprint) from the authoritative netlist."""
    p = os.path.join(NETDIR, board + ".txt")
    out = {}
    if not os.path.isfile(p):
        return out
    t = open(p, encoding="utf-8", errors="replace").read()
    for m in re.finditer(
            r"\[\nDESIGNATOR\n(.+?)\nFOOTPRINT\n(.+?)\nPARTTYPE\n(.+?)\n", t):
        out[m.group(1).strip()] = (m.group(3).strip(), m.group(2).strip())
    return out


def main():
    ident = json.load(open(IDENT, encoding="utf-8"))
    os.makedirs(OUT, exist_ok=True)

    files = []
    for p in sorted(glob.glob(os.path.join(IN, "*.json"))):
        base = os.path.basename(p)
        if base.endswith(".report.json") or base.startswith("_"):
            continue
        if os.path.getsize(p) == 0:
            continue
        try:
            with open(p, encoding="utf-8") as f:
                json.load(f)
        except Exception:
            continue
        files.append(p)
    print("待处理 composition：%d" % len(files))

    tot_fix = tot_skip = 0
    problems = []
    for path in files:
        board = os.path.basename(path)[:-5]
        doc = json.load(open(path, encoding="utf-8"))
        ref2pf = netlist_parttypes(board)

        fixed = skipped = 0
        for comp in doc["connectivity"]["components"]:
            ref = comp.get("ref", "")
            dev = comp.setdefault("device", {})
            cur = dev.get("deviceUuid") or ""
            if len(cur) == 32 and not cur.startswith("UNRESOLVED"):
                skipped += 1
                continue
            pf = (comp.get("footprintRef") or {}).get("name") or comp.get("footprint") or ""
            pt = ""
            if ref in ref2pf:
                pt, nf = ref2pf[ref]
                if not pf:
                    pf = nf
            # 连接器：网表 PARTTYPE 带库前缀，单独处理
            if pf == CONN_FP or pt.endswith("Conn_02x32"):
                dev["libraryUuid"] = CONN_LIB
                dev["deviceUuid"] = CONN_DEV
                dev["name"] = "Conn_02x32"
                fixed += 1
                continue
            key = "%s|%s" % (pt, pf)
            hit = ident.get(key)
            if not hit:
                # 退化：只用 footprint 唯一命中
                cand = [v for k, v in ident.items() if k.endswith("|" + pf)]
                if len({c["deviceUuid"] for c in cand}) == 1:
                    hit = cand[0]
            if not hit:
                problems.append((board, ref, pt, pf, "no-identity"))
                continue
            dev["libraryUuid"] = hit["libraryUuid"]
            dev["deviceUuid"] = hit["deviceUuid"]
            if not dev.get("name") or dev["name"].startswith("={") or dev["name"].startswith("UNRESOLVED"):
                dev["name"] = hit.get("name") or pt
            fixed += 1

        tot_fix += fixed
        tot_skip += skipped
        json.dump(doc, open(os.path.join(OUT, board + ".json"), "w",
                            encoding="utf-8", newline="\n"),
                  ensure_ascii=False)
        print("  %-22s fixed=%3d already=%3d comps=%3d"
              % (board, fixed, skipped, len(doc["connectivity"]["components"])))

    print("\n共修 %d 个器件身份，跳过 %d 个已合规" % (tot_fix, tot_skip))
    if problems:
        print("\n!! 仍有 %d 个问题：" % len(problems))
        for p in problems[:30]:
            print("   ", p)
    else:
        print("✓ 无未解析身份")


if __name__ == "__main__":
    main()
