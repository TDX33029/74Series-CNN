# -*- coding: utf-8 -*-
"""把 2026-12-11 全新导出的 73 板 Protel2 网表合并成全系统 jointly 模型。

输入: .work_route_20261205/bridge/netlists_fresh_20261211/*.enet (73 份)
输出: Simulation4/work/merged_fresh20261211.json

合并规则 (与 Simulation3/merge_joint_current.py 同核心, 但输入集换成最新导出集):
  - 以 "/" 开头的层级网名、普通网名、上电网名(GND/+5V/+VLED/+3V3 等):
        按名全局合并, 键 "G::<name>"
  - "$" 前缀网名 与 "AUTO_" 前缀网名: 板内局部, 键 "<board>::<name>"
  - 引脚键: "<board>|<ref>.<pin>"
这与旧规则的差异只有一处: 旧 merge_boards.py 把 AUTO_ 当全局(会把不同板的同名
AUTO 网错误短接), 本脚本按 merge_joint_current.py 的已验证规则把 AUTO_ 留板内。
"""
import hashlib
import json
import os
import sys
from collections import Counter

ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
NETDIR = os.path.join(ROOT, ".work_route_20261205", "bridge", "netlists_fresh_20261211")
OUT = os.path.join(ROOT, "Simulation4", "work", "merged_fresh20261211.json")
sys.path.insert(0, os.path.join(ROOT, "Simulation3"))
from merge_export import parse_protel2  # noqa: E402


def sha256(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def module_of(board):
    if board.startswith("B01A"):
        return "B01"
    if board.startswith("B02A"):
        return "B02"
    if board.startswith("B03A"):
        return "B03"
    if board.startswith("B04R"):
        return "B04R"
    if board.startswith("B05A"):
        return "B05"
    if board.startswith("B06A"):
        return "B06"
    if board.startswith("B07A"):
        return "B07"
    if board.startswith("B08A"):
        return "B08"
    if board.startswith("B09A"):
        return "B09"
    if board.startswith("B10A"):
        return "B10"
    if board.startswith("B11A"):
        return "B11"
    if board.startswith("B12A"):
        return "B12"
    if board.startswith("B13A"):
        return "B13"
    return board[:3]


def main():
    index = json.load(open(os.path.join(NETDIR, "INDEX.json"), encoding="utf-8"))
    files = index["boards"]
    if len(files) != 73:
        raise SystemExit("expected 73 boards, INDEX has %d" % len(files))

    comps, nets, pin_net = {}, {}, {}
    manifest = []
    parttypes = Counter()
    for rec in files:
        board = rec["board"]                    # e.g. B04R_CONV1-4
        path = os.path.join(NETDIR, rec["file"])  # rec.file == board + ".enet"
        if not os.path.exists(path):
            raise SystemExit("missing netlist " + path)
        if rec.get("sha256") and sha256(path) != rec["sha256"]:
            raise SystemExit("sha256 mismatch " + board)
        manifest.append({
            "board": board, "file": rec["file"], "module": module_of(board),
            "bytes": os.path.getsize(path), "sha256": rec.get("sha256", ""),
            "components": rec.get("components"), "nets": rec.get("nets"),
            "format": rec.get("format"),
        })
        bc, bn = parse_protel2(path)
        if not bc or not bn:
            raise SystemExit("empty parse %s (comps=%d nets=%d)" % (board, len(bc), len(bn)))
        mod = module_of(board)
        for ref, c in bc.items():
            q = "%s|%s" % (board, ref)
            if q in comps:
                raise SystemExit("duplicate comp %s" % q)
            comps[q] = dict(c, board=board, module=mod, ref=ref)
            parttypes[c.get("parttype", "")] += 1
        for name, pins in bn.items():
            key = ("%s::%s" % (board, name)) if name.startswith(("$", "AUTO_")) else ("G::" + name)
            for r, p in pins:
                q = "%s|%s.%s" % (board, r, p)
                if q in pin_net and pin_net[q] != key:
                    raise SystemExit("pin on two nets: %s %s %s" % (q, pin_net[q], key))
                pin_net[q] = key
                nets.setdefault(key, set()).add(q)

    bare = Counter(k.split("|", 1)[1] for k in comps)
    missing_pt = sorted(k for k, v in comps.items() if not v.get("parttype"))
    # 单脚网统计 (全局网只挂 1 个引脚 -> V5/悬空候选; 板内网单独计)
    single_global = sorted(k for k, v in nets.items() if k.startswith("G::") and len(v) < 2)
    single_local = sorted(k for k, v in nets.items() if not k.startswith("G::") and len(v) < 2)
    out = {
        "meta": {
            "source": "netlists/20261206-031426-B05-B10-latest (73 boards, Protel2, official bridge)",
            "boards": len(files),
            "rule": "direct global by name; $/AUTO_ board-local; key board|ref.pin",
            "manifest": manifest,
            "single_global_nets": len(single_global),
            "single_local_nets": len(single_local),
            "missing_parttype": missing_pt[:50],
            "parttype_kinds": len(parttypes),
        },
        "comps": comps,
        "dup_refs": sorted(r for r, c in bare.items() if c > 1),
        "pins": {q: k for q, k in sorted(pin_net.items())},
        "nets": {k: sorted(v) for k, v in sorted(nets.items())},
        "single_global": single_global,
        "single_local": single_local,
    }
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="\n") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print("boards %d  comps %d  dup_refs %d  nets %d  pins %d" %
          (len(files), len(comps), len(out["dup_refs"]), len(nets), len(pin_net)))
    print("global nets %d  local nets %d  parttype kinds %d  missing_parttype %d" %
          (sum(1 for k in nets if k.startswith("G::")),
           sum(1 for k in nets if not k.startswith("G::")),
           len(parttypes), len(missing_pt)))
    print("single-pin global nets %d  single-pin local nets %d" %
          (len(single_global), len(single_local)))
    print("single-global sample:", single_global[:15])
    print("wrote", OUT)
    return 0


if __name__ == "__main__":
    sys.exit(main())
