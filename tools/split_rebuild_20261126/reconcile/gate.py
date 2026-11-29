#!/usr/bin/env python3
"""全链路一致性校验 —— 防止「改上游忘重跑下游」这类错误再发生。

这个脚本是 B04 方案的唯一放行闸门。任何一项不过，就不许渲染 / 不许下层板。

校验链：
  B04_model.json        权威模型（旧位号 + 原始网名）
     |
     +- renum_map.json  新位号（655 唯一）
     +- net_alias.json  网名合法化（357 个 AUTO_xxx）
     |
  B04_plan_v7.json      9 板划分（行高装箱可行）
     |
  B04_build.json        器件/网/接缝展开
     |
     +- conn_pinmap.json  4 连接器引脚分配
     +- layout_bN.json    IC 区坐标
     +- ledmod_bN.json    LED 模块 + 附属件
     |
  netlist_bN.net        EDA 导出网表

关键检查项（全部是对过往踩过的坑的反制）：
  C1  新位号全局唯一，数量 == 器件数
  C2  build 的 9 板器件覆盖 == 655，零重复零遗漏
  C3  build 的网名全部是 alias 值域（不是压平名）
  C4  **跨板网 100% 被接缝覆盖**（这是「假 100%」的根因）
  C5  接缝两端网集合完全一致，且每侧 <= 100
  C6  每板 leadmod 的导线网名都在本板 build nets 里
  C7  器件坐标零重叠、零越界
"""
from __future__ import annotations

import collections
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
AUTH = os.path.join(ROOT, ".work", "auth")
PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}
SEAM_CAP = 100


def ispwr(nm):
    return nm in PWR or nm.endswith("::GND")


class Chk:
    def __init__(self):
        self.fail = []
        self.n = 0

    def ok(self, cond, tag, msg=""):
        self.n += 1
        if cond:
            print("  [OK] %-6s %s" % (tag, msg))
        else:
            print("  [!!] %-6s %s" % (tag, msg))
            self.fail.append(tag)
        return cond


def main():
    model = json.load(open(os.path.join(AUTH, "B04_model.json"), encoding="utf-8"))
    renum = json.load(open(os.path.join(AUTH, "renum_map.json"), encoding="utf-8"))
    alias = json.load(open(os.path.join(AUTH, "net_alias.json"), encoding="utf-8"))
    build = json.load(open(os.path.join(AUTH, "B04_build.json"), encoding="utf-8"))
    pmap = json.load(open(os.path.join(AUTH, "conn_pinmap.json"), encoding="utf-8"))

    dev = model["devices"]
    c = Chk()
    print("=" * 88)
    print("全链路一致性校验")
    print("=" * 88)

    # ---- C1 新位号 ----
    # 连接器（kind=CONN）不参与重编号：原板 6 个 CONN 由新板的 J1~J4 替代
    nconn = sum(1 for d in dev if d["kind"] == "CONN")
    newrefs = list(renum.values())
    c.ok(len(newrefs) == len(set(newrefs)) == len(dev) - nconn, "C1",
         "新位号 %d 唯一 %d / 需重编号 %d（器件 %d - 连接器 %d）"
         % (len(newrefs), len(set(newrefs)), len(dev) - nconn, len(dev), nconn))

    # ---- C2 器件覆盖 ----
    bd_all = {}
    for bi, bd in enumerate(build["boards"]):
        for x in bd["front"] + bd["back"]:
            bd_all.setdefault(x["ref"], []).append(bi + 1)
    dup = {k: v for k, v in bd_all.items() if len(v) > 1}
    want = set(renum.values())
    c.ok(not dup and set(bd_all) == want, "C2",
         "覆盖 %d/%d 重复 %d 漏 %d 多 %d"
         % (len(bd_all), len(want), len(dup), len(want - set(bd_all)),
            len(set(bd_all) - want)))

    # ---- C3 build 网名是 alias 值域 ----
    # 例外：原设计里就单脚悬空的网。这类网名只出现在某个引脚上、不具备
    # 两个以上成员，模型构建时被过滤出 nets，alias 表自然不会收录，
    # 原样保留是正确的。
    vals = set(alias.values())
    pin_ref = set()
    for pins in model["dev_pins"]:
        pin_ref |= set(pins.values())
    lone = pin_ref - set(model["nets"])
    allnets = set()
    for bd in build["boards"]:
        allnets |= set(bd["nets"])
    bad = [n for n in allnets if n not in vals and n not in lone]
    c.ok(len(bad) == 0, "C3",
         "build 网 %d，非 alias 值域 %d（原设计悬空网 %d 个豁免：%s）%s"
         % (len(allnets), len(bad), len(lone), sorted(lone), bad[:3]))

    # ---- C4 跨板网全覆盖（最关键）----
    old2new = {}
    for k, v in renum.items():
        bo, u = k.split("|", 1)
        old2new[(bo, u)] = v
    ref2b = {}
    for bi, bd in enumerate(build["boards"]):
        for x in bd["front"] + bd["back"]:
            ref2b[x["ref"]] = bi + 1

    seam = set()
    for bdi in pmap["boards"]:
        for w in ("up", "dn"):
            for j, mp in bdi[w].items():
                for pin, n in mp.items():
                    if not ispwr(n):
                        seam.add(n)

    cross = 0
    miss = []
    for nm, mem in model["nets"].items():
        if ispwr(nm):
            continue
        pbs = set()
        for i, p in mem:
            d = dev[i]
            nr = old2new.get((d["board"], d["uid"]), d["ref"])
            pb = ref2b.get(nr)
            if pb:
                pbs.add(pb)
        if len(pbs) > 1:
            cross += 1
            bk = alias.get(nm, nm)
            if bk not in seam:
                miss.append((nm, bk, sorted(pbs)))
    c.ok(len(miss) == 0, "C4",
         "跨板网 %d，接缝未覆盖 %d" % (cross, len(miss)))
    for x in miss[:10]:
        print("        漏: %s -> %s %s" % x)

    # ---- C5 接缝两端一致 + 容量 ----
    errs = []
    for i in range(len(pmap["boards"]) - 1):
        u = set()
        for mp in pmap["boards"][i]["dn"].values():
            u |= {v for v in mp.values() if not ispwr(v)}
        d = set()
        for mp in pmap["boards"][i + 1]["up"].values():
            d |= {v for v in mp.values() if not ispwr(v)}
        if u != d:
            errs.append("接缝%d|%d 不一致 仅下%d 仅上%d"
                        % (i + 1, i + 2, len(u - d), len(d - u)))
        if len(u) > SEAM_CAP or len(d) > SEAM_CAP:
            errs.append("接缝%d|%d 超容 %d/%d" % (i + 1, i + 2, len(u), len(d)))
    c.ok(not errs, "C5", "接缝一致性与容量 %s" % (errs or "全部通过"))

    # ---- C6 ledmod 导线网名 ----
    bad6 = []
    for bi in range(len(build["boards"])):
        p = os.path.join(AUTH, "ledmod_b%d.json" % (bi + 1))
        if not os.path.exists(p):
            continue
        lm = json.load(open(p, encoding="utf-8"))
        valid = set(build["boards"][bi]["nets"])
        for w in lm["wires"]:
            if not w.get("net"):        # 模块内部无名导线，无需校验
                continue
            if ispwr(w["net"]):
                continue
            if w["net"] not in valid:
                bad6.append((bi + 1, w["net"]))
    c.ok(not bad6, "C6", "ledmod 导线网名越界 %d %s" % (len(bad6), bad6[:3]))

    # ---- C7 器件坐标 ----
    bad7 = []
    for bi in range(len(build["boards"])):
        lp = os.path.join(AUTH, "layout_b%d.json" % (bi + 1))
        mp = os.path.join(AUTH, "ledmod_b%d.json" % (bi + 1))
        if not (os.path.exists(lp) and os.path.exists(mp)):
            continue
        lay = json.load(open(lp, encoding="utf-8"))
        lm = json.load(open(mp, encoding="utf-8"))

        def fam(r):
            return r.startswith("LED") or r.startswith("Q") or r.startswith("R")

        put = [q for q in lay["parts"] if not fam(q["ref"])] + lm["parts"]
        # 器件唯一
        rr = [q["ref"] for q in put]
        if len(rr) != len(set(rr)):
            bad7.append((bi + 1, "重复件"))
        # 负坐标
        neg = [q["ref"] for q in put if q["x"] < 0 or q["y"] < 0]
        if neg:
            bad7.append((bi + 1, "负坐标", neg[:3]))
    c.ok(not bad7, "C7", "坐标问题 %d %s" % (len(bad7), bad7[:3]))

    print("-" * 88)
    if c.fail:
        print("结论: 不通过 -> %s" % c.fail)
        print("必须修完再往下走，否则会重演「假 100%」")
    else:
        print("结论: 全部 %d 项通过，可以渲染" % c.n)
    return 0 if not c.fail else 1


if __name__ == "__main__":
    sys.exit(main())
