#!/usr/bin/env python3
"""从原板真实原理图 IR 重建 B04 组的权威模型。

关键修正（2026-11-28）：
  * `.work/models_all/*.json` 里的 `e9/e10/...` 是 **PCB 侧本地自动编号**，
    跨板比较毫无意义。真实网名在 `sch connectivity` 导出的 IR 里。
  * 网名分三类：
      - 全局网（`C1_ACC12` / `CLK` / `DATA0` ...）：跨原板同名即同一物理网，
        经各板连接器各 1 脚在背板相连。**必须按名字全局合并**。
      - 匿名网（`$2N2672` ...）：页内自动生成，跨板同名无意义 -> 加原板前缀。
      - `UNCONNECTED-(...)`：单脚占位，丢弃。
  * 无源件（R/Q/LED）按驱动链归属到 IC：
      IC -> R -> Q(pin1) , Q(pin3) -> LED(pin1) , LED(pin2) -> +VLED

输出 `.work/auth/B04_model.json`：
  devices[]  : 每片 IC + 每个随行无源件
  owner[]    : 无源件 -> 归属 IC 的索引（-1 表示自由）
  nets[]    : 全局网名 -> 成员索引列表（仅 IC/无源件，排除连接器）
  conn_pins  : 原板连接器每脚绑的网名（用于核对连接器脚位）
"""
from __future__ import annotations

import collections
import json
import os
import re
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
MERGED = os.path.join(ROOT, ".work", "b04_merged_ir.json")
OUTDIR = os.path.join(ROOT, ".work", "auth")

PWR = {"GND", "+5V", "+VLED", "+3V3", "VCC", "VDD", "AGND", "DGND"}


def out(s):
    try:
        print(s)
    except UnicodeEncodeError:
        print(s.encode("gbk", "replace").decode("gbk"))
    sys.stdout.flush()


def global_net_key(board, name):
    if name.startswith("$"):
        return "%s::%s" % (board, name)
    return name


def build():
    M = json.load(open(MERGED, encoding="utf-8"))

    devices = []          # {uid, board, ref, dev, name, fp, npin, kind}
    idx = {}              # (board, uid) -> global index
    pin_net = {}          # (board, uid, pin) -> netname

    for board in sorted(M):
        v = M[board]
        for uid, m in v["ics"].items():
            npin = m["npin"]
            if npin == 64:
                kind = "CONN"
            elif npin >= 14:
                kind = "IC"
            elif npin == 3:
                kind = "Q"
            elif npin == 2:
                ref = (m["ref"] or "")
                kind = "LED" if ref.upper().startswith("LED") else "R"
            else:
                kind = "X%d" % npin
            idx[(board, uid)] = len(devices)
            devices.append({"uid": uid, "board": board, "ref": m["ref"],
                            "dev": m["dev"], "name": m["name"], "fp": m["fp"],
                            "npin": npin, "kind": kind})
        for k, n in v["pin_net"].items():
            uid, pin = k.split("|")
            pin_net[(board, uid, pin)] = n

    # 每器件的 pin -> 全局网键
    dev_pins = [dict() for _ in devices]
    for (board, uid, pin), n in pin_net.items():
        g = idx[(board, uid)]
        if n.startswith("UNCONNECTED-"):
            continue
        dev_pins[g][pin] = global_net_key(board, n)

    # 网 -> 成员
    net_mem = collections.defaultdict(list)
    for g, pm in enumerate(dev_pins):
        for pin, n in pm.items():
            net_mem[n].append((g, pin))
    # 只保留 >=2 成员的网（单脚网无电气意义）
    nets = {n: mem for n, mem in net_mem.items() if len(mem) >= 2}
    # 反向：器件 -> 其参与的多成员网
    dev_nets = [set() for _ in devices]
    for n, mem in nets.items():
        for g, _p in mem:
            dev_nets[g].add(n)

    # ---- 无源件归属：IC -> R -> Q -> LED ----
    owner = [-1] * len(devices)

    def peers(g, net, kinds):
        return [h for h, _ in nets.get(net, []) if devices[h]["kind"] in kinds]

    # 1) Q 归到它 pin1 上的 R 所连的 IC
    q_owner = {}
    for g, d in enumerate(devices):
        if d["kind"] != "Q":
            continue
        pm = dev_pins[g]
        # pin1 = 基极 -> R ; pin3 = 集电极 -> LED
        r_cand = []
        for pin, net in pm.items():
            if pin == "2":
                continue
            r_cand += peers(g, net, {"R"})
        ic = None
        for r in r_cand:
            for pin, net in dev_pins[r].items():
                ics = peers(r, net, {"IC"})
                if ics:
                    ic = ics[0]
                    break
            if ic is not None:
                break
        if ic is None:
            # 退化：Q 直接连 IC
            for pin, net in pm.items():
                ics = peers(g, net, {"IC"})
                if ics:
                    ic = ics[0]
                    break
        owner[g] = ic if ic is not None else -1
        q_owner[g] = owner[g]

    # 2) R 归到 IC（自己连的 IC 优先，否则同链 Q 的 owner）
    for g, d in enumerate(devices):
        if d["kind"] != "R":
            continue
        ic = None
        for pin, net in dev_pins[g].items():
            ics = peers(g, net, {"IC"})
            if ics:
                ic = ics[0]
                break
        if ic is None:
            for pin, net in dev_pins[g].items():
                for h in peers(g, net, {"Q"}):
                    if q_owner.get(h, -1) >= 0:
                        ic = q_owner[h]
                        break
                if ic is not None:
                    break
        owner[g] = ic if ic is not None else -1

    # 3) LED 归到同链 Q 的 owner
    for g, d in enumerate(devices):
        if d["kind"] != "LED":
            continue
        ic = None
        for pin, net in dev_pins[g].items():
            for h in peers(g, net, {"Q"}):
                if q_owner.get(h, -1) >= 0:
                    ic = q_owner[h]
                    break
            if ic is not None:
                break
        owner[g] = ic if ic is not None else -1

    # 3b) LED 限流电阻：一脚 +VLED/+5V，另一脚只连一个 LED -> 跟该 LED 同属
    #     （这类 R 与 IC 之间隔了一个 Q，前面的规则抓不到）
    for g, d in enumerate(devices):
        if d["kind"] != "R" or owner[g] >= 0:
            continue
        src = None
        led = None
        for pin, net in dev_pins[g].items():
            if net in PWR:
                src = net
                continue
            for h, _ in nets.get(net, []):
                if devices[h]["kind"] == "LED":
                    led = h
                    break
        if src and led is not None:
            owner[g] = owner[led]
            d["role"] = "LED限流"

    # 4) Q 的 owner 若是 -1，但 R/LED 链能反推
    for g, d in enumerate(devices):
        if d["kind"] == "Q" and owner[g] < 0:
            for pin, net in dev_pins[g].items():
                for h in peers(g, net, {"R", "LED"}):
                    if owner[h] >= 0:
                        owner[g] = owner[h]
                        break
                if owner[g] >= 0:
                    break

    # 统计
    kinds = collections.Counter(d["kind"] for d in devices)
    out("器件构成: %s" % dict(sorted(kinds.items())))
    own = collections.Counter()
    for g, d in enumerate(devices):
        if d["kind"] in ("R", "Q", "LED"):
            own["归到IC" if owner[g] >= 0 else "无主"] += 1
    out("无源件归属: %s" % dict(own))
    # 每个 IC 带几个无源件
    cnt = collections.Counter(owner[g] for g, d in enumerate(devices)
                             if d["kind"] in ("R", "Q", "LED") and owner[g] >= 0)
    out("每 IC 随行无源件数分布: %s" % dict(sorted(collections.Counter(cnt.values()).items())))

    ics = [g for g, d in enumerate(devices) if d["kind"] == "IC"]
    out("IC 总数: %d" % len(ics))
    sig_nets = {n: m for n, m in nets.items() if n not in PWR
                and not any(devices[g]["kind"] == "CONN" for g, _ in m)}
    out("信号网（不含电源/不含连接器脚）: %d" % len(sig_nets))
    all_sig = {n: m for n, m in nets.items() if n not in PWR}
    out("信号网（含连接器脚）: %d" % len(all_sig))
    connc = sum(1 for n, m in all_sig.items()
                if any(devices[g]["kind"] == "CONN" for g, _ in m))
    out("  其中经连接器的: %d" % connc)

    os.makedirs(OUTDIR, exist_ok=True)
    rec = {
        "devices": devices,
        "owner": owner,
        "dev_pins": [pm for pm in dev_pins],
        "nets": {n: mem for n, mem in nets.items()},
        "power": sorted(PWR),
    }
    p = os.path.join(OUTDIR, "B04_model.json")
    json.dump(rec, open(p, "w", encoding="utf-8", newline="\n"),
              ensure_ascii=False, indent=1)
    out("-> %s" % p)

    # 校验：全局网名的连接器脚一致性
    bad = []
    for n, mem in all_sig.items():
        per = collections.Counter(devices[g]["board"] for g, _ in mem
                                  if devices[g]["kind"] == "CONN")
        for b, c in per.items():
            if c != 1:
                bad.append((n, b, c))
    out("连接器脚一致性异常（同板同网多脚）: %d" % len(bad))
    for x in bad[:8]:
        out("   " + str(x))
    return 0


if __name__ == "__main__":
    sys.exit(build())
