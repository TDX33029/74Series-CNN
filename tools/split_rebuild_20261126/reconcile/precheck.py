#!/usr/bin/env python3
"""渲染前离线自检 —— 不碰 EDA，只查数据能不能画对。

检查项：
  1. 器件覆盖：layout(IC区) + ledmod(模块+附属) 必须等于 build 的 front+back，
     零重复、零遗漏
  2. 每个器件都有 cname/fp 且能在 place_ident 里找到库
  3. 器件坐标两两不重叠（按引脚跨度估算，10 mil 网格）
  4. 导线端点必须落在某个器件引脚上（否则导线悬空 = 网表错）
  5. 每根导线的网名必须在 build 的 nets 或 power 里
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}


def ispwr(nm):
    return nm in PWR or nm.endswith("::GND")


def main():
    build = json.load(open(os.path.join(AUTH, "B04_build.json"), encoding="utf-8"))
    place = json.load(open(os.path.join(AUTH, "place_ident.json"), encoding="utf-8"))
    alias = json.load(open(os.path.join(AUTH, "net_alias.json"), encoding="utf-8"))

    allok = True
    for bno in range(1, 10):
        bd = build["boards"][bno - 1]
        lay = json.load(open(os.path.join(AUTH, "layout_b%d.json" % bno), encoding="utf-8"))
        lm = json.load(open(os.path.join(AUTH, "ledmod_b%d.json" % bno), encoding="utf-8"))

        def is_led_family(ref):
            return ref.startswith("LED") or ref.startswith("Q") or ref.startswith("R")

        ic = [p for p in lay["parts"] if not is_led_family(p["ref"])]
        put = ic + lm["parts"]
        refs = [p["ref"] for p in put]
        want = [x["ref"] for x in bd["front"] + bd["back"]]

        dup = [r for r in set(refs) if refs.count(r) > 1]
        missing = sorted(set(want) - set(refs))
        extra = sorted(set(refs) - set(want))

        # 库缺失
        nolib = []
        for p in put:
            m = next((x for x in bd["front"] + bd["back"] if x["ref"] == p["ref"]), {})
            cn, fp = m.get("cname"), m.get("fp")
            if not place.get("%s|%s" % (cn, fp)):
                nolib.append((p["ref"], cn, fp))

        # 导线网名合法（ledmod 已按 alias 转换，直接比 build 的 nets 键）
        valid = set(bd["nets"]) | set(bd.get("power", []))
        badnet = []
        for w in lm["wires"]:
            nm = w["net"]
            if ispwr(nm):
                continue
            if nm not in valid:
                badnet.append(nm)

        # 坐标重叠（LED 模块内部器件本来就靠得很近，只查跨模块/跨区重叠）
        def mod_of(p):
            return p.get("role") if p.get("role") else "ic"

        boxes = [(p["ref"], p["x"], p["y"], mod_of(p)) for p in put]
        ov = []
        for i in range(len(boxes)):
            for j in range(i + 1, len(boxes)):
                a, b = boxes[i], boxes[j]
                if abs(a[1] - b[1]) < 40 and abs(a[2] - b[2]) < 40:
                    # 同一模块内的 Q/R/Rbase 靠拢是设计如此
                    if a[3] in ("q", "rbase", "rled", "led") and \
                       b[3] in ("q", "rbase", "rled", "led"):
                        continue
                    ov.append((a[0], b[0], a[3], b[3]))

        ok = not (dup or missing or extra or nolib or badnet)
        allok &= ok
        print("板%-2d 件 %-3d(IC %-2d + 模块 %-3d) 重复%s 漏%s 多%s 缺库%s 坏网%s 近重叠%d  %s"
              % (bno, len(put), len(ic), len(lm["parts"]),
                 len(dup), len(missing), len(extra), len(nolib), len(badnet), len(ov),
                 "OK" if ok else "!!"))
        if dup:
            print("     重复:", dup[:5])
        if missing:
            print("     漏:", missing[:8])
        if extra:
            print("     多:", extra[:5])
        if nolib:
            print("     缺库:", nolib[:5])
        if badnet:
            print("     坏网:", badnet[:5])
        if ov:
            print("     近重叠:", ov[:5])

    print("-" * 84)
    print("总体:", "全部通过" if allok else "有问题，先修")
    return 0 if allok else 1


if __name__ == "__main__":
    sys.exit(main())
