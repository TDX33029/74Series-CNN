#!/usr/bin/env python3
"""B04-B10 拆分板原理图对账：live .enet 网表 vs 权威 split_netlists。

判据（与 B04-2B 验收一致）：
  1. partition equality —— 哪些引脚属于同一网络必须一致（$2N 匿名网名不可靠）
  2. named-net textual —— 非 $2N 网名必须逐字一致

用法:
  python -I reconcile.py --board B06-1A_CONV2 --enet <path>
  python -I reconcile.py --board <b> --enet <p> --legacy J20501
"""
import argparse
import collections
import json
import os
import re
import sys


def parse_authoritative(path, legacy_exclude):
    """PROTEL 网表 -> {(ref, pin): netname}"""
    lines = open(path, encoding="utf-8", errors="replace").read().splitlines()
    start = [i for i, l in enumerate(lines) if l.strip() == "("]
    if not start:
        raise SystemExit(f"no net section in {path}")
    nets = collections.OrderedDict()
    cur = None
    for l in lines[start[0]:]:
        s = l.strip()
        if s == "(":
            cur = {"name": None, "pins": []}
        elif s == ")":
            if cur and cur["name"]:
                nets[cur["name"]] = cur["pins"]
            cur = None
        elif cur is not None:
            if cur["name"] is None:
                cur["name"] = s
            elif s:
                m = re.match(r"^(\S+)-(\S+)\s", s)
                if m:
                    cur["pins"].append((m.group(1), m.group(2)))
    auth = {}
    for n, ps in nets.items():
        for r, p in ps:
            if r in legacy_exclude:
                continue
            auth[(r, p)] = n
    return auth


def parse_enet(path):
    """EasyEDA .enet -> {(ref, pin): netname}"""
    en = json.load(open(path, encoding="utf-8"))
    live = {}
    for _uid, c in en["components"].items():
        des = c["props"].get("Designator")
        for pn, pi in (c.get("pinInfoMap") or {}).items():
            live[(des, pn)] = pi.get("net") or ""
    return live


def partition(pin2net, pins):
    g = collections.defaultdict(set)
    for p in pins:
        g[pin2net.get(p, "__MISSING__")].add(p)
    return frozenset(frozenset(v) for v in g.values())


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--board", required=True)
    ap.add_argument("--enet", required=True)
    ap.add_argument("--netlist", default=None)
    ap.add_argument(
        "--legacy",
        default="",
        help=(
            "comma separated legacy connectors to exclude from the authoritative "
            "netlist (only for boards whose netlist carries BOTH an old connector "
            "and its J_B* replacement). Do NOT pass the board's real connector."
        ),
    )
    ap.add_argument(
        "--alias",
        default="",
        help="rename live designator, e.g. J1=J_B042B (legacy=live)",
    )
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    here = os.path.dirname(os.path.abspath(__file__))
    netlist = a.netlist or os.path.join(here, "..", "split_netlists", a.board + ".txt")
    legacy = {x.strip() for x in a.legacy.split(",") if x.strip()}
    alias = {}
    for pair in a.alias.split(","):
        if "=" in pair:
            k, v = pair.split("=", 1)
            alias[k.strip()] = v.strip()

    auth = parse_authoritative(netlist, legacy)
    live = parse_enet(a.enet)
    if alias:
        live = {(alias.get(r, r), p): n for (r, p), n in live.items()}

    # live may contain parts not in netlist (extra parts) -> detect separately
    live_refs = {r for r, _ in live}
    auth_refs = {r for r, _ in auth}
    extra_parts = sorted(live_refs - auth_refs)

    pins = set(auth)
    common = [p for p in pins if p in live]
    missing = sorted(p for p in pins if p not in live)

    pa = partition(auth, common)
    pl = partition({p: live[p] for p in common}, common)
    named_bad = [
        (p, auth[p], live[p])
        for p in common
        if not auth[p].startswith("$2N") and auth[p] != live[p]
    ]

    result = {
        "board": a.board,
        "authPins": len(pins),
        "livePins": len(live),
        "matched": len(common),
        "missingPins": len(missing),
        "missingSample": missing[:10],
        "extraParts": extra_parts,
        "partitionEqual": pa == pl,
        "authGroups": len(pa),
        "liveGroups": len(pl),
        "namedMismatch": len(named_bad),
        "namedMismatchSample": named_bad[:10],
        "pass": (not missing) and pa == pl and not named_bad and not extra_parts,
    }
    if a.json:
        print(json.dumps(result, ensure_ascii=False, indent=1))
    else:
        print(f"{result['board']}: {'PASS' if result['pass'] else 'FAIL'}  "
              f"auth={result['authPins']} matched={result['matched']} "
              f"missing={result['missingPins']} extraParts={len(extra_parts)} "
              f"partitionEqual={result['partitionEqual']} namedMismatch={result['namedMismatch']}")
    sys.exit(0 if result["pass"] else 1)


if __name__ == "__main__":
    main()
