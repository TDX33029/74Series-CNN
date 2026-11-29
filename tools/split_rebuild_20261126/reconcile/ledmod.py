#!/usr/bin/env python3
"""LED 模块生成器 v2 —— 严格照 docs/LED_MODULE_SCHEMATIC.md + 实测修正。

相对 v1 的三处关键修正（都是实测出来的，不能凭文档猜）：

1. **导线带网名**。实测 `sch_PrimitiveWire.create([...], "NET")` 的网名会
   直接进 Protel2 网表，并且能和 NetFlag 的电源网合并。所以模块内部
   6 根导线全部带真实网名，**一个网络标签都不用贴**。
   实测证据：导线 "WIRE_TEST_NET" 把 R901-2 / R902-1 合并成一个网；
   导线 "GND" 与 GND 电源符号合并，网表里 GND 段同时含两者。

2. **引脚极性按真实网表定旋转**。网表里 R 的极性不统一
   （117 个 Rled 是 pin1=+VLED->rot90，2 个是 pin2=+VLED->rot270；
   Rbase 全部 pin1=Q.B->rot90）。极性表来自 reconcile/ledroles.py
   的校验结果 .work/auth/ledroles.json，逐模块读取。

3. **附属件单独处理**。不是每个 LED 都属于标准模块：
   - 电源指示灯：无组 LED + 1 个 R（+5V -> LEDPWR_A）
   - 并联冗余件：Q/R 与模块内器件并联（板1 的 Q62/R77/R79/R82）
   - 退化件：两脚都接 GND 的 LED、只有一脚的 LED
   这些用「导线带网名 + 电源符号」单独成排画，不套标准模块几何。

实测引脚几何（单位 0.01 inch，器件中心为原点）：
    R  rot90 : pin1=(0,-20) pin2=(0,+20)
    R  rot270: pin1=(0,+20) pin2=(0,-20)
    LED rot270: C/pin1=(0,+20)  A/pin2=(0,-20)
    Q  rot0  : B/pin1=(-10,0) C/pin3=(+10,+20) E/pin2=(+10,-20)
"""
from __future__ import annotations

import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

AUTH = os.path.join(ROOT, ".work", "auth")
PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}


def ispwr(nm):
    return nm in PWR or nm.endswith("::GND")


# ---- 模块内相对偏移（以 Rled 中心为原点），照 Board6 样板 ----
OFF = {
    "rbase": (-60, 40),
    "q":     (-40, 20),
    "rled":  (0, 0),
    "led":   (0, 50),
}
ROT_FIXED = {"q": 0, "led": 270}

# 引脚相对器件中心的偏移，按旋转区分
PIN_OFF = {
    ("r", 90):   {"1": (0, -20), "2": (0, +20)},
    ("r", 270):  {"1": (0, +20), "2": (0, -20)},
    ("led", 270): {"1": (0, +20), "2": (0, -20)},
    ("q", 0):    {"1": (-10, 0), "3": (+10, +20), "2": (+10, -20)},
}


def module_geometry(ox, oy, rled_rot, rbase_rot):
    """返回某模块在画布上的绝对几何。ox,oy 是模块原点（Rled 中心）。"""
    ctr = {k: (ox + dx, oy + dy) for k, (dx, dy) in OFF.items()}

    def pin(dev, num):
        rot = {"rled": rled_rot, "rbase": rbase_rot,
               "q": ROT_FIXED["q"], "led": ROT_FIXED["led"]}[dev]
        cx, cy = ctr[dev]
        dx, dy = PIN_OFF[(dev if dev in ("q", "led") else "r", rot)][num]
        return (cx + dx, cy + dy)

    p = {
        "rled1": pin("rled", "1"), "rled2": pin("rled", "2"),
        "rbase1": pin("rbase", "1"), "rbase2": pin("rbase", "2"),
        "ledC": pin("led", "1"), "ledA": pin("led", "2"),
        "qB": pin("q", "1"), "qC": pin("q", "3"), "qE": pin("q", "2"),
    }
    return {"center": ctr, "pins": p}


def seg(a, b):
    return [a[0], a[1], b[0], b[1]]


def build_module(p, nets):
    """给一个模块生成 6 根导线。

    网名规则（重要）：**只有需要跨出模块的网才带名字**。
      - +VLED / GND        必须带名（PCB 电源网靠它）
      - sig_net            必须带名（出模块接 IC / 跨板）
      - anode/coll/base 三段：默认不带名，因为导线本身就建立了电气连接。
        但如果该网在本板还有**模块外的成员**（例如并联冗余件 R77/R82、
        或直接连到 IC），就必须带名，否则模块外的那个脚悬空。
    nets 里的 *_needs_name 标志由调用方按本板网表算出。
    """
    def nm(key):
        return nets[key] if nets.get(key + "_needs_name") else None

    w = []
    # 1) +VLED -> Rled 的电源脚
    vp = "rled1" if nets["vled_pin"] == "1" else "rled2"
    w.append((seg((p[vp][0], p[vp][1] - 8), p[vp]), "+VLED"))
    # 2) Rled 另一脚 -> LED.A
    ap = "rled2" if nets["vled_pin"] == "1" else "rled1"
    w.append((seg(p[ap], p["ledA"]), nm("anode_net")))
    # 3) LED.C -> Q.C （折线）
    w.append(([p["ledC"][0], p["ledC"][1], p["qC"][0], p["ledC"][1],
               p["qC"][0], p["qC"][1]], nm("coll_net")))
    # 4) Q.B -> Rbase 的基极脚
    bp = "rbase1" if nets["base_pin"] == "1" else "rbase2"
    w.append((seg(p["qB"], p[bp]), nm("base_net")))
    # 5) Q.E -> GND
    w.append((seg(p["qE"], (p["qE"][0], p["qE"][1] + 8)), "GND"))
    # 6) Rbase 另一脚 -> 外部信号
    sp = "rbase2" if nets["base_pin"] == "1" else "rbase1"
    w.append((seg(p[sp], (p[sp][0], p[sp][1] + (8 if sp == "rbase2" else -8))),
              nets["sig_net"]))
    return w


class Planner:
    PITCH_X = 110
    PITCH_Y = 150
    PER_ROW = 10

    def __init__(self, roles, anchor_parts, orphan_parts, need_name=None):
        self.roles = roles
        self.anchor_parts = anchor_parts
        self.orphans = orphan_parts
        # {anchor: {"anode_net": bool, "coll_net": bool, "base_net": bool}}
        # 该网在本板是否有模块外成员；没有就不带名
        self.need_name = need_name or {}

    def build(self, x0, y0):
        parts, wires, flags, labels = [], [], [], []
        anchors = sorted(self.roles, key=lambda a: self.roles[a]["led"])
        for i, an in enumerate(anchors):
            r, c = divmod(i, self.PER_ROW)
            ox = x0 + c * self.PITCH_X
            oy = y0 + r * self.PITCH_Y
            ro = self.roles[an]
            g = module_geometry(ox, oy, ro["rled_rot"], ro["rbase_rot"])
            ctr = g["center"]

            parts.append({"ref": ro["rled"], "x": ctr["rled"][0], "y": ctr["rled"][1],
                          "rot": ro["rled_rot"], "role": "rled"})
            parts.append({"ref": an, "x": ctr["led"][0], "y": ctr["led"][1],
                          "rot": 270, "role": "led"})
            parts.append({"ref": ro["q"], "x": ctr["q"][0], "y": ctr["q"][1],
                          "rot": 0, "role": "q"})
            parts.append({"ref": ro["rbase"], "x": ctr["rbase"][0], "y": ctr["rbase"][1],
                          "rot": ro["rbase_rot"], "role": "rbase"})

            nets = {
                "vled_pin": ro["vled_pin"],
                "anode_net": ro["led_anode_net"],
                "coll_net": ro["qcoll_net"],
                "base_net": ro["qbase_net"],
                "base_pin": ro["qbase_pin"],
                "sig_net": ro["sig_net"],
            }
            # 三段内部网是否需要名字：本板该网有模块外的成员才算需要。
            # 板1 的并联冗余件（R77/R82/Q62 等）就是这种情况，必须留名。
            for key in ("anode_net", "coll_net", "base_net"):
                nets[key + "_needs_name"] = self.need_name[an][key]
            for pts, nm in build_module(g["pins"], nets):
                wires.append({"pts": pts, "net": nm})

            # 只有电源符号，不贴信号标签
            vp = g["pins"]["rled1" if ro["vled_pin"] == "1" else "rled2"]
            flags.append({"kind": "Power", "net": "+VLED",
                          "x": vp[0], "y": vp[1] - 8})
            qe = g["pins"]["qE"]
            flags.append({"kind": "Ground", "net": "GND",
                          "x": qe[0], "y": qe[1] + 8})

        # ---- 附属件：单独一排，导线带网名 ----
        if self.orphans:
            rows = (len(anchors) + self.PER_ROW - 1) // self.PER_ROW
            oy2 = y0 + rows * self.PITCH_Y + 40
            for j, o in enumerate(self.orphans):
                r2, c2 = divmod(j, self.PER_ROW)
                cx = x0 + c2 * 110
                cy = oy2 + r2 * 100
                rot = 90 if o["kind"] == "R" else 0
                parts.append({"ref": o["ref"], "x": cx, "y": cy,
                              "rot": rot, "role": "orphan"})
                # 每个引脚拉一根短导线并带网名。
                # 引脚偏移必须按实际旋转取（实测）：
                #   R  rot90 : pin1(0,-20) pin2(0,+20)   竖直
                #   LED rot0 : pin1/C(-20,0) pin2/A(+20,0) 水平
                #   Q  rot0  : B(-10,0) C(+10,+20) E(+10,-20)
                # 之前 LED 误用竖直偏移，导线端点没落在引脚上，
                # 导致 LED23.pin2 在网表里孤立（板4 验收挂在这一条）。
                OFF_PIN = {
                    ("R", 90): {"1": (0, -20), "2": (0, 20)},
                    ("LED", 0): {"1": (-20, 0), "2": (20, 0)},
                    ("Q", 0): {"1": (-10, 0), "3": (10, 20), "2": (10, -20)},
                }
                pins = o["pins"]          # {pin: net}
                for num, nm in sorted(pins.items()):
                    on = OFF_PIN.get((o["kind"], rot), {}).get(num)
                    if not on:
                        continue
                    px, py = cx + on[0], cy + on[1]
                    # 引出方向：沿引脚方向再拉 12，避开器件本体
                    ex = (12 if on[0] > 0 else -12) if on[0] else 0
                    ey = (12 if on[1] > 0 else -12) if on[1] else 0
                    if not ex and not ey:
                        ey = -12
                    wires.append({"pts": [px, py, px + ex, py + ey], "net": nm})
                    if ispwr(nm):
                        flags.append({"kind": "Ground" if "GND" in nm else "Power",
                                      "net": nm, "x": px + ex, "y": py + ey})
        return {"parts": parts, "wires": wires, "flags": flags, "labels": labels}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", type=int, default=0, help="0 = 全部")
    a = ap.parse_args()

    build = json.load(open(os.path.join(AUTH, "B04_build.json"), encoding="utf-8"))
    roles_all = json.load(open(os.path.join(AUTH, "ledroles.json"), encoding="utf-8"))
    model = json.load(open(os.path.join(AUTH, "B04_model.json"), encoding="utf-8"))
    renum = json.load(open(os.path.join(AUTH, "renum_map.json"), encoding="utf-8"))
    alias = json.load(open(os.path.join(AUTH, "net_alias.json"), encoding="utf-8"))

    dev = model["devices"]
    dp = model["dev_pins"]
    midx = {(d["board"], d["uid"]): i for i, d in enumerate(dev)}
    new2old = {}
    for k, v in renum.items():
        bo, u = k.split("|", 1)
        new2old[v] = (bo, u)

    def raw_pins(ref):
        p = new2old.get(ref)
        i = midx.get(p) if p else None
        return {str(k): v for k, v in dp[i].items()} if i is not None else {}

    bnos = range(1, 10) if a.board == 0 else [a.board]
    tot = {"parts": 0, "wires": 0, "flags": 0}
    for bno in bnos:
        bd = build["boards"][bno - 1]
        roles = roles_all[str(bno)]

        # anchor 件：补齐 qbase_pin / vled_pin（ledroles 里已有 vled_pin?）
        for an, ro in roles.items():
            rp = raw_pins(ro["rbase"])
            bp = [p for p, n in rp.items() if n == ro["qbase_net"]]
            ro["qbase_pin"] = bp[0] if bp else "1"
            ro["vled_pin"] = "1" if ro["rled_rot"] == 90 else "2"
            # 网名统一走 alias（build 的 nets 键就是 alias 的输出值）
            for k in ("led_anode_net", "qbase_net", "qcoll_net", "sig_net"):
                v = ro.get(k)
                if v:
                    ro[k] = alias.get(v, v)

        anchor_refs = set()
        for an, ro in roles.items():
            anchor_refs |= {an, ro["q"], ro["rled"], ro["rbase"]}

        # 三段内部网是否需要名字：看本板该网的成员里，有没有模块外的器件。
        # 没有就说明这根线只在模块内，导线自身即可建立连接，不必带名
        # （否则就是 AUTO_2Nxxxx 这类纯噪音，user 已明确指出要清掉）。
        need_name = {}
        for an, ro in roles.items():
            inside = {an, ro["q"], ro["rled"], ro["rbase"]}
            need_name[an] = {}
            for key, netkey in (("anode_net", "led_anode_net"),
                                ("coll_net", "qcoll_net"),
                                ("base_net", "qbase_net")):
                nm = ro.get(netkey)
                mem = bd["nets"].get(nm, []) if nm else []
                outs = [r for r, p in mem if r not in inside]
                need_name[an][key] = bool(outs)

        byref = {}
        for x in bd["front"] + bd["back"]:
            byref[x["ref"]] = x

        orphans = []
        for x in bd["front"] + bd["back"]:
            if x["ref"] in anchor_refs:
                continue
            if not (x["ref"].startswith("LED") or x["ref"].startswith("Q")
                    or x["ref"].startswith("R")):
                continue
            orphans.append({"ref": x["ref"], "kind": x["kind"],
                            "cname": x["cname"], "fp": x["fp"],
                            "pins": {p: alias.get(n, n)
                                     for p, n in raw_pins(x["ref"]).items()}})

        P = Planner(roles, byref, orphans, need_name)
        res = P.build(300, 1500)
        # 补件元数据
        for p in res["parts"]:
            src = byref.get(p["ref"])
            if src:
                p["cname"] = src["cname"]
                p["fp"] = src["fp"]

        out = os.path.join(AUTH, "ledmod_b%d.json" % bno)
        json.dump(res, open(out, "w", encoding="utf-8", newline="\n"),
                  ensure_ascii=False, indent=1)
        n_named = sum(1 for w in res["wires"] if w["net"])
        n_anon = sum(1 for w in res["wires"] if not w["net"])
        n_pwr = sum(1 for w in res["wires"] if w["net"] in PWR)
        print("板%-2d  模块 %-3d  器件 %-3d  导线 %-3d（电源 %-2d 有名 %-2d 无名 %-2d）"
              " 电源符号 %-2d 附属件 %-2d"
              % (bno, len(roles), len(res["parts"]), len(res["wires"]),
                 n_pwr, n_named - n_pwr, n_anon,
                 len(res["flags"]), len(orphans)))
        tot["parts"] += len(res["parts"])
        tot["wires"] += len(res["wires"])
        tot["flags"] += len(res["flags"])
        tot["named"] = tot.get("named", 0) + n_named
        tot["anon"] = tot.get("anon", 0) + n_anon

    print("-" * 84)
    print("合计  器件 %d  导线 %d（有名 %d / 无名 %d）  电源符号 %d"
          % (tot["parts"], tot["wires"], tot.get("named", 0),
             tot.get("anon", 0), tot["flags"]))
    return 0


if __name__ == "__main__":
    sys.exit(main())
