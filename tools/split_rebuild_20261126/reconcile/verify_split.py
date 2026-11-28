#!/usr/bin/env python3
"""按「网络划分」验收拆分板，忽略位号命名差异。

原理：拆分板是否正确，唯一可靠判据是「哪些引脚同网」，而不是位号叫什么。
       页面用语义位号（LED_PSUM4），plan 用序号（LED4），两者是同一器件。

映射办法：用 plan 的 pin_nets 与页面实际网名比对，两者都来自源板同一信号，
          网名前缀不同（页面 /B08_S09_FC1/FC_PSUM4 vs plan 同）。先看是否文本相同。

用法:
  python -I verify_split.py --plan plans/B08-2A_FC1 --enet <x.enet> [--json]
"""
import argparse
import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")


def parse_protel(path):
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    start = [i for i, l in enumerate(lines) if l.strip() == "("]
    if not start:
        return None
    auth = {}
    cur = None
    for l in lines[start[0]:]:
        s = l.strip()
        if s == "(":
            cur = {"name": None, "pins": []}
        elif s == ")":
            if cur and cur["name"]:
                for r, p in cur["pins"]:
                    auth[(r, p)] = cur["name"]
            cur = None
        elif cur is not None:
            if cur["name"] is None:
                cur["name"] = s
            elif s:
                m = re.match(r"^(\S+)-(\S+)\s", s)
                if m:
                    cur["pins"].append((m.group(1), m.group(2)))
    return auth


def parse_enet(path):
    en = json.load(open(path, encoding="utf-8"))
    live = {}
    for _uid, c in en["components"].items():
        des = c["props"].get("Designator")
        if not des:
            continue
        for pn, pi in (c.get("pinInfoMap") or {}).items():
            live[(des, pn)] = pi.get("net") or ""
    return live


def partition(pin2net, pins):
    g = collections.defaultdict(set)
    for p in pins:
        g[pin2net.get(p, "__MISSING__")].add(p)
    return frozenset(frozenset(v) for v in g.values())


def group_sizes(pin2net, pins):
    c = collections.Counter(pin2net.get(p, "__MISSING__") for p in pins)
    return collections.Counter(c.values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True, help="plans/<name> dir")
    ap.add_argument("--enet", required=True)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    pi = json.load(open(os.path.join(a.plan, "plan_input.json"), encoding="utf-8"))
    name = pi.get("name")
    source = pi.get("source")
    members = set(pi.get("members") or [])
    plan_nets = set(pi.get("pin_nets") or [])

    nl = os.path.join(ROOT, "split_netlists", name + ".txt")
    auth = parse_protel(nl) if os.path.exists(nl) else None
    live = parse_enet(a.enet)

    live_parts = {r for r, _ in live}
    live_nets = {n for n in live.values() if n and not n.startswith("$")}

    # 位号别名：页面语义名 <-> plan 序号名，按「网络」配对
    # 页面某器件的所有网 >=1 个命中 plan_nets -> 视为 plan 中某成员
    part_nets = collections.defaultdict(set)
    for (r, _p), n in live.items():
        if n and not n.startswith("$"):
            part_nets[r].add(n)

    matched_parts = {r for r, ns in part_nets.items() if ns & plan_nets}
    extra = sorted(live_parts - matched_parts)

    res = {
        "board": name,
        "source": source,
        "planMembers": len(members),
        "liveParts": len(live_parts),
        "partsOnPlanNets": len(matched_parts),
        "extraParts": extra,
        "extraCount": len(extra),
        "planNets": len(plan_nets),
        "liveNets": len(live_nets),
        "netsMissingOnPage": sorted(plan_nets - live_nets),
        "netsExtraOnPage": sorted(live_nets - plan_nets - {n for n in live_nets if n.startswith("/") and source and source in n}),
        "netOverlap": len(plan_nets & live_nets),
    }
    # 连接器：页面上的 J 开头器件
    res["connectors"] = sorted(r for r in live_parts if r.startswith("J"))

    if auth is not None:
        common = [p for p in auth if p in live]
        pa = partition(auth, common)
        pl = partition({p: live[p] for p in common}, common)
        res["authPins"] = len(auth)
        res["matchedPins"] = len(common)
        res["partitionEqual"] = pa == pl
        res["authGroupSizes"] = dict(group_sizes(auth, common))
        res["liveGroupSizes"] = dict(group_sizes({p: live[p] for p in common}, common))
        res["authOnlyGroups"] = len(pa - pl)
        # 位号别名板：partition 对不上是预期的（auth 用 LED4，live 用 LED_PSUM4）
        res["aliasLikely"] = res["authOnlyGroups"] > 0 and res["extraCount"] > 0

    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print(f"{name}: live={res['liveParts']} onPlan={res['partsOnPlanNets']} "
              f"extra={res['extraCount']} nets={res['netOverlap']}/{res['planNets']} "
              f"conn={res['connectors']}")
        if res["extraParts"]:
            print(f"  extra: {res['extraParts']}")
        if res["netsMissingOnPage"]:
            print(f"  netsMissing: {res['netsMissingOnPage'][:6]}")


if __name__ == "__main__":
    main()
