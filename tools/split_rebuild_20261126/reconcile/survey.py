#!/usr/bin/env python3
"""全量体检：把 EDA 里的 93 块 Board 逐一映射到权威网表并核对。

判据与单板 audit.py 一致（partition equality + 命名网逐字）。EDA 侧数据用
预先导出的 .enet 快照目录 —— 本脚本纯离线，不连接 EDA。

用法:
  python -I survey.py --boards board_map.tsv --enets <dir> [--plans plans] [--json out.json]
"""
import argparse
import collections
import glob
import json
import os
import re
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.join(HERE, "..")


def parse_authoritative(path):
    """PROTEL 网表 -> {(ref, pin): netname}"""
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


def compare(auth, live):
    common = [p for p in auth if p in live]
    pa = partition(auth, common)
    pl = partition({p: live[p] for p in common}, common)
    named_bad = [
        [p[0], p[1], auth[p], live[p]]
        for p in common
        if not auth[p].startswith("$2N") and auth[p] != live[p]
    ]
    missing_pins = sorted(p for p in auth if p not in live)
    extra_parts = sorted({r for r, _ in live} - {r for r, _ in auth})
    missing_parts = sorted({r for r, _ in auth} - {r for r, _ in live})
    return {
        "authPins": len(auth),
        "livePins": len(live),
        "matchedPins": len(common),
        "missingPins": len(missing_pins),
        "missingParts": missing_parts,
        "extraParts": extra_parts,
        "partitionEqual": pa == pl,
        "authGroups": len(pa),
        "liveGroups": len(pl),
        "namedMismatch": len(named_bad),
        "namedSample": named_bad[:5],
        "wiredPins": sum(1 for n in live.values() if n),
        "pass": (
            not missing_pins
            and not extra_parts
            and not missing_parts
            and pa == pl
            and not named_bad
        ),
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--boards", required=True, help="board_map.tsv: name\tschUUID\tschName\tpcbUUID\tpcbName")
    ap.add_argument("--enets", required=True, help="dir of <name>.enet snapshots")
    ap.add_argument("--plans", default=os.path.join(ROOT, "plans"))
    ap.add_argument("--netlists", default=os.path.join(ROOT, "split_netlists"))
    ap.add_argument("--json", default=None)
    a = ap.parse_args()

    # plan 目录名 -> 权威网表
    plan_names = sorted(
        d for d in os.listdir(a.plans) if os.path.isdir(os.path.join(a.plans, d))
    )
    netlists = {}
    for n in plan_names:
        p = os.path.join(a.netlists, n + ".txt")
        if os.path.exists(p):
            netlists[n] = p

    rows = []
    for line in open(a.boards, encoding="utf-8").read().splitlines():
        if not line.strip():
            continue
        parts = line.split("\t")
        board = parts[0]
        enet = os.path.join(a.enets, board + ".enet")
        rec = {"board": board, "enet": os.path.exists(enet)}
        if not rec["enet"]:
            rec["status"] = "no-enet"
            rows.append(rec)
            continue
        # 该板对应哪份权威网表？用 plan 目录名推导：B04-2A_CONV1 -> B04-2A
        cand = None
        for n in netlists:
            if board == n or board.startswith(n + "_"):
                if cand is None or len(n) > len(cand):
                    cand = n
        if not cand:
            rec["status"] = "no-netlist"
            rec["availablePlans"] = len(netlists)
            rows.append(rec)
            continue
        rec["netlist"] = cand
        auth = parse_authoritative(netlists[cand])
        live = parse_enet(enet)
        if auth is None:
            rec["status"] = "bad-netlist"
            rows.append(rec)
            continue
        rec.update(compare(auth, live))
        rec["status"] = "PASS" if rec["pass"] else "FAIL"
        rows.append(rec)

    for r in rows:
        if r["status"] == "PASS":
            print(f"PASS  {r['board']:<20} {r['wiredPins']}/{r['livePins']}")
        elif r["status"] == "FAIL":
            print(
                f"FAIL  {r['board']:<20} {r['wiredPins']}/{r['livePins']} "
                f"part={r['partitionEqual']} named={r['namedMismatch']} "
                f"missPin={r['missingPins']} extra={len(r['extraParts'])} "
                f"missPart={len(r['missingParts'])}"
            )
        else:
            print(f"{r['status']:<5} {r['board']:<20}")

    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(rows, f, ensure_ascii=False, indent=1)
        print(f"\nwrote {a.json}")
    ok = sum(1 for r in rows if r["status"] == "PASS")
    print(f"\nsummary: {ok} PASS / {len(rows)} boards")


if __name__ == "__main__":
    main()
