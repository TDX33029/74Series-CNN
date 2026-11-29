#!/usr/bin/env python3
"""校验 119 个 LED 模块的引脚极性角色，为 ledmod v2 定旋转。

关键：build["nets"] 剔除了电源网，所以电源端必须回权威模型 B04_model.json
（dev_pins / nets）去查，不能用 build 的数据。

网表实测：R 的极性不统一 —— 有的 R.pin1 接 +VLED，有的 R.pin2 接 +VLED。
Q / LED 的引脚角色恒定：Q.3=C, Q.1=B, Q.2=E; LED.1=C, LED.2=A。

输出 .work/auth/ledroles.json
"""
from __future__ import annotations

import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}


def ispwr(nm):
    return nm in PWR or nm.endswith("::GND")


def main():
    build = json.load(open(os.path.join(ROOT, ".work", "auth", "B04_build.json"),
                           encoding="utf-8"))
    model = json.load(open(os.path.join(ROOT, ".work", "auth", "B04_model.json"),
                           encoding="utf-8"))
    renum = json.load(open(os.path.join(ROOT, ".work", "auth", "renum_map.json"),
                           encoding="utf-8"))

    dev = model["devices"]
    dp = model["dev_pins"]
    midx = {(d["board"], d["uid"]): i for i, d in enumerate(dev)}
    # 新位号 -> (board, uid)
    new2old = {}
    for k, v in renum.items():
        bo, u = k.split("|", 1)
        new2old[v] = (bo, u)

    def raw_pins(ref):
        """新位号 -> {pin: 原始网名}（含电源）"""
        p = new2old.get(ref)
        if not p:
            return None
        i = midx.get(p)
        if i is None:
            return None
        return {str(k): v for k, v in dp[i].items()}

    out = {}
    bad = []
    stats = {"rled90": 0, "rled270": 0, "rbase90": 0, "rbase270": 0}
    noold = []

    for bi, bd in enumerate(build["boards"]):
        bno = bi + 1
        groups = {}
        for x in bd["back"]:
            a = x.get("anchor_led")
            if a:
                groups.setdefault(a, []).append(x)
        leds = {f["ref"]: f for f in bd["front"] if f["ref"].startswith("LED")}

        ob = {}
        for anchor, lst in groups.items():
            qs = [x for x in lst if x["kind"] == "Q"]
            rs = [x for x in lst if x["kind"] == "R"]
            if anchor not in leds or len(qs) != 1 or len(rs) != 2:
                bad.append((bno, anchor, "组构成异常", anchor in leds, len(qs), len(rs)))
                continue
            q = qs[0]

            lp = raw_pins(anchor)
            qp = raw_pins(q["ref"])
            if lp is None or qp is None:
                noold.append((bno, anchor, q["ref"]))
                continue

            # Q 角色：3=C, 1=B, 2=E
            qc, qb, qe = qp.get("3"), qp.get("1"), qp.get("2")
            if not ispwr(qe or ""):
                bad.append((bno, anchor, "Q.pin2 不是电源地", qe))
            # LED 角色：1=C 接 Q.C, 2=A 接 Rled
            if lp.get("1") != qc:
                bad.append((bno, anchor, "LED.pin1 != Q.pin3", lp.get("1"), qc))
            led_a = lp.get("2")

            rled = rbase = None
            for r in rs:
                rp = raw_pins(r["ref"])
                if not rp:
                    continue
                if led_a in rp.values():
                    rled = (r, rp)
                elif qb in rp.values():
                    rbase = (r, rp)
            if not rled or not rbase:
                bad.append((bno, anchor, "角色识别失败",
                            [(x["ref"], raw_pins(x["ref"])) for x in rs]))
                continue
            (rf, rp), (bf, rb) = rled, rbase

            vp = [p for p, n in rp.items() if n == "+VLED"]
            if len(vp) != 1:
                bad.append((bno, anchor, "Rled 无 +VLED 端", rp))
                continue
            rled_rot = 90 if vp[0] == "1" else 270

            bp = [p for p, n in rb.items() if n == qb]
            if len(bp) != 1:
                bad.append((bno, anchor, "Rbase 无 Q.B 端", rb))
                continue
            rbase_rot = 90 if bp[0] == "1" else 270
            other = "2" if bp[0] == "1" else "1"
            sig = rb.get(other)
            if not sig or ispwr(sig):
                bad.append((bno, anchor, "Rbase 信号端异常", sig))
                continue

            ob[anchor] = {
                "led": anchor, "q": q["ref"],
                "rled": rf["ref"], "rled_rot": rled_rot,
                "rbase": bf["ref"], "rbase_rot": rbase_rot,
                "led_anode_net": led_a, "qbase_net": qb,
                "qcoll_net": qc, "sig_net": sig,
            }
            stats["rled%d" % rled_rot] += 1
            stats["rbase%d" % rbase_rot] += 1

        out[bno] = ob

    print("=" * 84)
    print("LED 模块极性校验（电源端取自权威模型）")
    print("=" * 84)
    print("  模块 %d 个" % sum(len(v) for v in out.values()))
    print("  Rled  rot90=%d  rot270=%d" % (stats["rled90"], stats["rled270"]))
    print("  Rbase rot90=%d  rot270=%d" % (stats["rbase90"], stats["rbase270"]))
    print("  无原始位号映射 %d %s" % (len(noold), noold[:6]))
    print("  异常 %d" % len(bad))
    for x in bad[:30]:
        print("    ", x)

    p = os.path.join(ROOT, ".work", "auth", "ledroles.json")
    json.dump(out, open(p, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    print()
    print("-> %s" % p)
    return 1 if (bad or noold) else 0


if __name__ == "__main__":
    sys.exit(main())
