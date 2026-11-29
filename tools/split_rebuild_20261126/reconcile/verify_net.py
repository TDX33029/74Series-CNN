#!/usr/bin/env python3
"""把 EDA 导出的 Protel2 网表与权威模型逐网逐脚比对。

这是原理图是否正确的唯一判据 —— 不看图面好不好看，只看网表。

用法：
  python -I reconcile/verify_net.py --board 1
"""
from __future__ import annotations

import argparse
import collections
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BUILD = os.path.join(ROOT, ".work", "auth", "B04_build.json")

PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}


def log(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def ispwr(nm):
    return nm in PWR or nm.endswith("::GND")


def parse_protel2(text):
    """返回 {net: {(ref,pin), ...}}，只取 ( 开头到 ) 结尾的网络段。"""
    nets = {}
    lines = [l.rstrip("\r") for l in text.split("\n")]
    i = 0
    n = len(lines)
    while i < n:
        if lines[i].strip() == "(":
            i += 1
            if i >= n:
                break
            name = lines[i].strip()
            i += 1
            members = set()
            while i < n and lines[i].strip() != ")":
                parts = lines[i].split()
                if len(parts) >= 2 and "-" in parts[0]:
                    ref, pin = parts[0].rsplit("-", 1)
                    members.add((ref, pin))
                i += 1
            i += 1
            if name and members:
                nets.setdefault(name, set()).update(members)
        else:
            i += 1
    return nets


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, required=True)
    a = ap.parse_args()

    build = json.load(open(BUILD, encoding="utf-8"))
    bd = build["boards"][a.board - 1]
    path = os.path.join(ROOT, ".work", "auth", "netlist_b%d.net" % a.board)
    if not os.path.exists(path):
        log("!! 没有网表文件 %s，先跑 draw_sch --stage netlist" % path)
        return 2
    text = open(path, encoding="utf-8", errors="replace").read()
    got = parse_protel2(text)

    # 权威：本板网表。注意不能只看 len(mem)>=2 ——
    # 跨板网在本板常常只有 1 个成员，那也必须出现在网表里。
    exp = {}
    for nm, mem in bd["nets"].items():
        exp[nm] = {(str(r), str(p)) for r, p in mem}

    log("=" * 88)
    log("网表比对  板 %d" % a.board)
    log("=" * 88)
    log("  权威网 %d 个（含单成员跨板网）" % len(exp))
    log("  EDA 网 %d 个" % len(got))

    # 只比对本板器件涉及的网
    myrefs = {f["ref"] for f in bd["front"]} | {b["ref"] for b in bd["back"]}

    missing = []      # 权威有、EDA 没有
    extra = []        # EDA 有、权威没有
    mismatch = []     # 名字对上但成员不同

    for nm, mem in exp.items():
        if nm not in got:
            missing.append((nm, sorted(mem)))
            continue
        g = {m for m in got[nm] if m[0] in myrefs}
        e = {m for m in mem if m[0] in myrefs}
        if g != e:
            mismatch.append((nm, sorted(e - g), sorted(g - e)))

    for nm, mem in got.items():
        if nm in exp:
            continue
        # EDA 自动生成的网名（N1, N2...）属于引脚直连，允许
        touched = {m for m in mem if m[0] in myrefs}
        if touched and not re.match(r"^N\d+$", nm):
            extra.append((nm, sorted(touched)))

    log("")
    log("  缺失网 %d" % len(missing))
    for nm, mem in missing[:8]:
        log("    - %s  期望成员 %s" % (nm, mem[:4]))
    log("  成员不符 %d" % len(mismatch))
    for nm, lack, add in mismatch[:8]:
        log("    - %s  少 %s  多 %s" % (nm, lack[:3], add[:3]))
    log("  多余网 %d" % len(extra))
    for nm, mem in extra[:8]:
        log("    - %s  成员 %s" % (nm, mem[:4]))

    # 交叉核对：每个本板引脚的网归属
    pin_exp = {}
    for nm, mem in exp.items():
        for ref, pin in mem:
            if ref in myrefs:
                pin_exp[(ref, pin)] = nm
    pin_got = {}
    for nm, mem in got.items():
        for ref, pin in mem:
            if ref in myrefs:
                pin_got[(ref, pin)] = nm

    okp = badp = 0
    bad_pins = []
    for k, nm in pin_exp.items():
        if k in pin_got:
            g = pin_got[k]
            # EDA 可能把 /path/net 简称成 net 的后缀，比对时容忍路径前缀差异
            if g == nm or nm.endswith("/" + g) or g.endswith("/" + nm.split("/")[-1]) \
               or nm.split("/")[-1] == g.split("/")[-1]:
                okp += 1
            else:
                badp += 1
                bad_pins.append((k, nm, g))
        else:
            badp += 1
            bad_pins.append((k, nm, None))

    log("")
    log("  引脚级: 对上 %d / 不符 %d （共 %d）" % (okp, badp, len(pin_exp)))
    for k, e, g in bad_pins[:10]:
        log("    - %s:%s 期望 %s 实际 %s" % (k[0], k[1], e, g))

    score = okp / max(1, len(pin_exp))
    log("")
    log("  引脚匹配率 %.1f%%" % (100 * score))
    log("  判定: %s" % ("通过" if badp == 0 else ("部分通过" if score > 0.9 else "失败")))
    return 0 if badp == 0 else 1


if __name__ == "__main__":
    sys.exit(main())
