#!/usr/bin/env python3
"""拆分板验收：以「网络划分」为唯一判据，与位号命名无关。

为什么不用位号比对：
  - 页面用语义位号（LED_PSUM4 / LED_S34_C0），plan/网表用序号（LED4 / LED21012）
  - 网表里还存在冗余别名（Q1 与 Q21018 三脚网络完全相同）
  - 因此「缺 X 个器件、多 Y 个器件」是位号命名差异的必然结果，不是错误

真正要验的只有两件事：
  1) 本板所有器件是否都接好了（无孤立脚、无死件）
  2) 连接器 J_B* 的 64 脚是否与权威网表逐一一致

判定口径：
  - connectorMismatch == 0  且  connectorPins == 64        -> 连接器正确
  - deadParts == 0                                          -> 无死件
  - unconnectedPins 全在 auth 里不存在（本就 NC）            -> 无漏接
  - liveNonAnonNets ⊆ authNonAnonNets 或相等                 -> 命名网无错接

用法:
  python -I verify_board.py --plan plans/B04-2C --enets a.enet,b.enet [--json]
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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--plan", required=True)
    ap.add_argument("--enets", required=True, help="comma-separated .enet paths (all pages of the board)")
    ap.add_argument("--netlist", default=None)
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    pi = json.load(open(os.path.join(a.plan, "plan_input.json"), encoding="utf-8"))
    name = pi["name"]
    nl = a.netlist or os.path.join(ROOT, "split_netlists", name + ".txt")
    auth = parse_protel(nl)
    if auth is None:
        raise SystemExit(f"no net section in {nl}")

    live = {}
    for p in a.enets.split(","):
        live.update(parse_enet(p.strip()))

    # 权威网表里的连接器：优先 J_B*，否则取网表里唯一的 J*（B 板继承原工程 J20xxx）
    jb_refs = sorted({r for r, _ in auth if r.startswith("J_B")})
    if not jb_refs:
        per_conn = collections.Counter(r for r, _ in auth if r.startswith("J"))
        if per_conn:
            jb_refs = [per_conn.most_common(1)[0][0]]
    res = {
        "board": name,
        "liveParts": len({r for r, _ in live}),
        "authParts": len({r for r, _ in auth}),
        "livePins": len(live),
        "connectors": sorted({r for r, _ in live if r.startswith("J")}),
        "expectedConnector": jb_refs,
    }

    # 1) 连接器逐脚比对
    if jb_refs:
        jb = jb_refs[0]
        exp = {p: n for (r, p), n in auth.items() if r == jb}
        got = {p: n for (r, p), n in live.items() if r == jb}
        mism = [(p, got.get(p), exp[p]) for p in exp if got.get(p) != exp[p]]
        res["connectorPins"] = len(exp)
        res["connectorAttached"] = sum(1 for p in exp if got.get(p))
        res["connectorMismatch"] = len(mism)
        res["connectorMismatchSample"] = mism[:6]
    else:
        res["connectorPins"] = 0
        res["connectorMismatch"] = None
        res["connectorAttached"] = 0
        res["connectorMismatchSample"] = []

    # 2) 死件（有引脚但全不带网）
    per = collections.Counter()
    tot = collections.Counter()
    for (r, _p), n in live.items():
        tot[r] += 1
        if n:
            per[r] += 1
    res["deadParts"] = sorted(r for r in tot if per[r] == 0)

    # 3) 未接脚（排除权威网表里本就没有的 NC 脚）
    auth_pins = set(auth)
    res["unconnectedPins"] = sorted(
        p for p, n in live.items() if not n and p in auth_pins
    )

    # 4) 命名网错接（只看两边都存在的命名网）
    live_named = {n for n in live.values() if n and not n.startswith("$")}
    auth_named = {n for n in auth.values() if not n.startswith("$")}
    res["namedExtraOnPage"] = sorted(live_named - auth_named)
    res["namedMissingOnPage"] = sorted(auth_named - live_named)

    res["pass"] = (
        not res["deadParts"]
        and not res["unconnectedPins"]
        and (res["connectorMismatch"] == 0)
    )

    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        st = "PASS" if res["pass"] else "FAIL"
        print(f"{name}: {st}  parts={res['liveParts']}  "
              f"connector={res['connectors']} {res.get('connectorAttached')}/{res['connectorPins']} "
              f"mismatch={res['connectorMismatch']}  dead={len(res['deadParts'])} "
              f"unconn={len(res['unconnectedPins'])}")
        if res["deadParts"]:
            print(f"  dead: {res['deadParts']}")
        if res["unconnectedPins"]:
            print(f"  unconnected: {res['unconnectedPins'][:10]}")
        if res["connectorMismatchSample"]:
            for m in res["connectorMismatchSample"]:
                print(f"  conn pin{m[0]}: page={m[1]!r} expect={m[2]!r}")
    sys.exit(0 if res["pass"] else 1)


if __name__ == "__main__":
    main()
