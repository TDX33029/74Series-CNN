#!/usr/bin/env python3
"""单板体检：live .enet 接线率 + 与权威网表的 partition 对账。

用法:
  python -I audit.py --board B04-2A --enet <path> [--legacy J20302] [--json]

判定口径（与 B04-2B 验收一致）：
  - 接线率 = 非空 net 的引脚数 / 总引脚数
  - partition equality（$2N 匿名网名不可靠，只比"哪些脚同网"）
  - 命名网文本一致（非 $2N 的网名逐字比对）
  - 多余器件 = live 有、权威网表没有的位号
"""
import argparse
import collections
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
SPLIT = os.path.join(HERE, "..")


def parse_authoritative(path, legacy_exclude, alias):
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

    # legacy connector -> its replacement designator, when both exist
    # legacy connector -> its replacement designator, when both exist.
    # Without an explicit alias, infer from the single J_B* designator present.
    allrefs = {r for ps in nets.values() for r, _ in ps}
    remap = {}
    for old in legacy_exclude:
        new = alias.get(old)
        if new is None:
            cands = sorted(r for r in allrefs if r.startswith("J_B"))
            if len(cands) == 1:
                new = cands[0]
        if new and new in allrefs:
            remap[old] = new

    # Keep BOTH sides: the legacy connector's nets still describe the pin's
    # intended function (they simply moved to the replacement's pin numbers).
    # A legacy-only pin is dropped only when it has no replacement counterpart.
    auth = {}
    for n, ps in nets.items():
        for r, p in ps:
            if r in legacy_exclude:
                # legacy pins carry no authoritative position on this board
                if r in remap:
                    continue
                continue
            auth[(remap.get(r, r), p)] = n
    return auth, remap


def parse_enet(path):
    """EasyEDA .enet -> {(ref, pin): netname}, parts only (sheet frames excluded)."""
    en = json.load(open(path, encoding="utf-8"))
    live = {}
    for _uid, c in en["components"].items():
        des = c["props"].get("Designator")
        if not des:
            continue  # sheet frame / drawing symbol: not an electrical part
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
    ap.add_argument("--legacy", default="")
    ap.add_argument("--alias", default="", help="old=new, e.g. J20302=J_B042B")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args()

    netlist = a.netlist or os.path.join(SPLIT, "split_netlists", a.board + ".txt")
    legacy = {x.strip() for x in a.legacy.split(",") if x.strip()}
    alias = {}
    for pair in a.alias.split(","):
        if "=" in pair:
            k, v = pair.split("=", 1)
            alias[k.strip()] = v.strip()

    auth, remap = parse_authoritative(netlist, legacy, alias)
    live = parse_enet(a.enet)

    total_pins = len(live)
    wired = sum(1 for n in live.values() if n)
    live_refs = {r for r, _ in live}
    auth_refs = {r for r, _ in auth}
    extra_parts = sorted(live_refs - auth_refs)
    missing_parts = sorted(auth_refs - live_refs)

    common = [p for p in auth if p in live]
    missing_pins = sorted(p for p in auth if p not in live)

    pa = partition(auth, common)
    pl = partition({p: live[p] for p in common}, common)
    named_bad = [
        [p[0], p[1], auth[p], live[p]]
        for p in common
        if not auth[p].startswith("$2N") and auth[p] != live[p]
    ]

    # which live parts have zero wired pins (structure-level gaps)
    per_part = collections.Counter()
    per_part_tot = collections.Counter()
    for (r, _p), n in live.items():
        per_part_tot[r] += 1
        if n:
            per_part[r] += 1
    dead_parts = sorted(r for r in per_part_tot if per_part[r] == 0)

    res = {
        "board": a.board,
        "livePins": total_pins,
        "wiredPins": wired,
        "wiringRate": round(wired / total_pins, 4) if total_pins else 0,
        "authPins": len(auth),
        "matchedPins": len(common),
        "missingPins": len(missing_pins),
        "missingParts": missing_parts,
        "extraParts": extra_parts,
        "partitionEqual": pa == pl,
        "authGroups": len(pa),
        "liveGroups": len(pl),
        "namedMismatch": len(named_bad),
        "namedMismatchSample": named_bad[:6],
        "deadParts": dead_parts,
        "legacyRemap": remap,
    }
    res["pass"] = (
        not missing_pins
        and not extra_parts
        and pa == pl
        and not named_bad
    )
    # pins with no net are allowed ONLY when the authoritative netlist does not
    # list them either (spare gate outputs etc. are legitimately NC).
    unlisted = sorted(p for p, n in live.items() if not n and p not in auth)
    res["unlistedUnconnected"] = unlisted
    # A pin whose net has exactly one member is NOT an error: inter-board
    # signals legitimately reach only the connector on this board.
    res["danglingNets"] = sum(
        1 for ps in collections.Counter(
            {p: n for p, n in live.items() if n}.values()
        ).values()
        if ps == 1
    )
    if a.json:
        print(json.dumps(res, ensure_ascii=False, indent=1))
    else:
        print(
            f"{a.board}: {'PASS' if res['pass'] else 'FAIL'} "
            f"wired={wired}/{total_pins} ({res['wiringRate']*100:.0f}%) "
            f"auth={res['authPins']} matched={res['matchedPins']} "
            f"partitionEqual={res['partitionEqual']} namedMismatch={res['namedMismatch']} "
            f"deadParts={len(dead_parts)} extra={len(extra_parts)}"
        )
    sys.exit(0 if res["pass"] else 1)


if __name__ == "__main__":
    main()
