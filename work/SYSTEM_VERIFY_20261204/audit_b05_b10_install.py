# -*- coding: utf-8 -*-
"""B05-B10 60p physical-install + physical-pad-network audit.

Read-only: consumes connector_pads_fresh.json (EDA PCB pad snapshot).
No EDA access, no schematic netlist substitution.
"""
import csv
import json
import math
import os
import time
from collections import Counter

ROOT = os.path.dirname(os.path.abspath(__file__))
PADS = os.path.join(ROOT, "connector_pads_fresh.json")
PROJECTS = os.path.join(
    os.path.dirname(os.path.dirname(ROOT)),
    "tools", "split_rebuild_20261126", ".work", "auth", "split_projects.json",
)
OUT_MD = os.path.join(ROOT, "B05_B10_CONNECTOR_INSTALL_AUDIT.md")
OUT_JSON = os.path.join(ROOT, "B05_B10_CONNECTOR_INSTALL_PROBLEMS.json")
OUT_CSV = os.path.join(ROOT, "B05_B10_CONNECTOR_PAIR_MATRIX.csv")

POWER = ("GND", "+5V", "+VLED")
SKIP_PREFIX = ("SPARE", "$", "AUTO_")
DY = -2817.4          # uniform board-to-board translation, no flip/mirror
TOL = 0.5             # mil, physical pad coincidence
MODULES = [
    ("B05", "B05A_POOL1"),
    ("B06", "B06A_CONV2"),
    ("B07", "B07A_POOL2"),
    ("B08", "B08A_FC1"),
    ("B09", "B09A_FC2"),
    ("B10", "B10A_ARGMAX"),
]


def load_pad_rows():
    rows = json.load(open(PADS, encoding="utf-8"))
    return {r["board"]: r for r in rows}


def load_board_order():
    meta = json.load(open(PROJECTS, encoding="utf-8"))
    out = {}
    for module, group in MODULES:
        out[module] = list(meta[group]["boards"].keys())
    return out


def connector(rows, board, ref):
    r = rows.get(board)
    if not r:
        return None
    return next((c for c in r["connectors"] if c["designator"] == ref), None)


def is_power(net):
    return net in POWER


def is_signal(net):
    return bool(net) and not is_power(net) and not net.startswith(SKIP_PREFIX)


def sig_count(c):
    return sum(1 for p in c["pads"] if is_signal(p["net"]))


def edge(c):
    ys = [p["y"] for p in c["pads"]]
    return "TOP" if min(ys) > 1600 else "BOTTOM" if max(ys) < 1600 else "?"


def layer_name(layer):
    return {1: "L1", 2: "L2"}.get(layer, "L%s" % layer)


def audit_pair(rows, upper, u, lower, l):
    a = connector(rows, upper, u)
    b = connector(rows, lower, l)
    base = {
        "upper": upper, "upper_ref": u, "lower": lower, "lower_ref": l,
        "pair": "%s %s -> %s %s" % (upper, u, lower, l),
    }
    if not a or not b:
        return dict(base, status="MISSING", geometry=0,
                    upper_sig=None, lower_sig=None)
    coincident = []
    unmatched = []
    for q in a["pads"]:
        m = min(b["pads"], key=lambda z: (z["x"] - q["x"]) ** 2 + ((z["y"] + DY) - q["y"]) ** 2)
        d = math.hypot(q["x"] - m["x"], (m["y"] + DY) - q["y"])
        if d <= TOL:
            coincident.append((q, m, d))
        else:
            unmatched.append((q, d))

    same_pin = sum(1 for q, m, d in coincident if q["n"] == m["n"])
    net_same = sum(1 for q, m, d in coincident if q["net"] == m["net"])
    sig_mismatch = sum(
        1 for q, m, d in coincident
        if q["net"] != m["net"] and (is_signal(q["net"]) or is_signal(m["net"]))
    )
    power_mismatch = sum(
        1 for q, m, d in coincident
        if q["net"] != m["net"] and (is_power(q["net"]) or is_power(m["net"]))
    )
    pin_swap = sum(1 for q, m, d in coincident if q["n"] != m["n"])
    net_swap = sum(1 for q, m, d in coincident if q["net"] != m["net"])
    bad = [
        (q["n"], q["net"], m["n"], m["net"])
        for q, m, d in coincident if q["net"] != m["net"]
    ]
    max_dev = max((d for q, m, d in coincident), default=None)

    if len(coincident) == 60 and same_pin == 60 and net_same == 60:
        status = "PASS"
    elif len(coincident) == 60:
        status = "PIN_ORDER_SWAP"
    else:
        status = "NO_GEOMETRY"

    return dict(
        base,
        status=status,
        geometry=len(coincident),
        unmatched=len(unmatched),
        same_pin=same_pin,
        net_same=net_same,
        sig_mismatch=sig_mismatch,
        power_mismatch=power_mismatch,
        pin_swap=pin_swap,
        net_swap=net_swap,
        max_dev=max_dev,
        upper_layer=a["layer"],
        lower_layer=b["layer"],
        upper_edge=edge(a),
        lower_edge=edge(b),
        upper_y=[min(p["y"] for p in a["pads"]), max(p["y"] for p in a["pads"])],
        lower_y=[min(p["y"] for p in b["pads"]), max(p["y"] for p in b["pads"])],
        upper_sig=sig_count(a),
        lower_sig=sig_count(b),
        bad=bad,
        coincident=coincident,
    )


def all_spare_connectors(rows, order):
    out = []
    for module in order:
        for board in order[module]:
            for c in rows.get(board, {}).get("connectors", []):
                if len(c["pads"]) != 60:
                    continue
                if sig_count(c) == 0:
                    out.append({
                        "module": module, "board": board,
                        "ref": c["designator"], "layer": c["layer"],
                        "edge": edge(c),
                    })
    return out


def b3_violations(rows, order):
    out = []
    for module in order:
        for board in order[module]:
            conns = {c["designator"]: c for c in rows.get(board, {}).get("connectors", [])
                     if len(c["pads"]) == 60}
            for ref, expected in (("J1", "TOP"), ("J2", "TOP"), ("J3", "BOTTOM"), ("J4", "BOTTOM")):
                c = conns.get(ref)
                if c and edge(c) != expected:
                    out.append({
                        "module": module, "board": board, "ref": ref,
                        "actual_edge": edge(c), "expected_edge": expected,
                        "actual_layer": c["layer"], "signals": sig_count(c),
                    })
    return out


def power_pattern(rows, order):
    bad = []
    total = 0
    for module in order:
        for board in order[module]:
            for c in rows.get(board, {}).get("connectors", []):
                if len(c["pads"]) != 60:
                    continue
                total += 1
                pins = {str(p["n"]): p["net"] for p in c["pads"]}
                expected = {}
                for n in range(1, 5):
                    expected[str(n)] = "GND"
                for n in range(5, 9):
                    expected[str(n)] = "+5V"
                for n in range(9, 11):
                    expected[str(n)] = "+VLED"
                diff = [(n, pins.get(n), v) for n, v in expected.items() if pins.get(n) != v]
                empty = [n for n, v in pins.items() if not v]
                if diff or empty:
                    bad.append({"board": board, "ref": c["designator"], "diff": diff[:10], "empty": empty[:10]})
    return total, bad


def main():
    rows = load_pad_rows()
    order = load_board_order()
    pairs = []
    for module in order:
        boards = order[module]
        for i in range(len(boards) - 1):
            up, dn = boards[i], boards[i + 1]
            for u, l in (("J3", "J1"), ("J4", "J2")):
                r = audit_pair(rows, up, u, dn, l)
                r["module"] = module
                r["seam"] = "%s -> %s" % (up, dn)
                r["active"] = bool(r.get("upper_sig") or r.get("lower_sig"))
                pairs.append(r)

    # counts
    total_boards = sum(len(order[m]) for m in order)
    total_connectors = sum(
        1 for m in order for b in order[m]
        for c in rows.get(b, {}).get("connectors", []) if len(c["pads"]) == 60
    )
    total_seams = sum(len(order[m]) - 1 for m in order)
    pass_pairs = [p for p in pairs if p["status"] == "PASS"]
    pin_swaps = [p for p in pairs if p["status"] == "PIN_ORDER_SWAP"]
    no_geom = [p for p in pairs if p["status"] == "NO_GEOMETRY"]
    active_pairs = [p for p in pairs if p["active"]]
    active_bad = [p for p in active_pairs if p["status"] != "PASS"]

    # B3 and spare
    b3 = b3_violations(rows, order)
    spares = all_spare_connectors(rows, order)
    pw_total, pw_bad = power_pattern(rows, order)

    # layer-combination stats for PASS pairs
    layer_stats = Counter("%s/%s" % (layer_name(p["upper_layer"]), layer_name(p["lower_layer"])) for p in pass_pairs)

    # per-module table
    per_module = []
    for module in order:
        mp = [p for p in pairs if p["module"] == module]
        ma = [p for p in mp if p["active"]]
        per_module.append({
            "module": module,
            "boards": len(order[module]),
            "seams": len(order[module]) - 1,
            "pairs": len(mp),
            "pass": sum(1 for p in mp if p["status"] == "PASS"),
            "pin_swap": sum(1 for p in mp if p["status"] == "PIN_ORDER_SWAP"),
            "no_geometry": sum(1 for p in mp if p["status"] == "NO_GEOMETRY"),
            "active": len(ma),
            "active_pass": sum(1 for p in ma if p["status"] == "PASS"),
            "active_bad": [p["pair"] for p in ma if p["status"] != "PASS"],
        })

    # problem list
    problems = []
    for p in pin_swaps:
        problems.append({
            "id": "P0-NET-%s" % ("B06" if p["module"] == "B06" else "B09"),
            "severity": "P0",
            "type": "physical-net-swap",
            "pair": p["pair"],
            "active_signals_upper": p["upper_sig"],
            "active_signals_lower": p["lower_sig"],
            "geometry": "%d/60" % p["geometry"],
            "same_pin": "%d/60" % p["same_pin"],
            "signal_mismatch": p["sig_mismatch"],
            "power_mismatch": p["power_mismatch"],
            "description": (
                "60/60 焊盘在物理上重合，但奇偶脚成对互换：J3 的 n 脚落到 J1 的 n±1 脚。"
                "50 个信号网全部接错；10 个电源脚仍然是 GND/+5V/+VLED 同名，0 个电源脚错位，"
                "因此不会电源短路，但主信号总线整体错位。"
            ),
            "evidence": p["bad"][:12],
        })
    for i, p in enumerate(no_geom, 1):
        problems.append({
            "id": "P1-GEOM-%s-%02d" % (p["module"], i),
            "severity": "P1",
            "type": "no-physical-mate",
            "pair": p["pair"],
            "geometry": "%d/60" % p["geometry"],
            "upper_sig": p["upper_sig"],
            "lower_sig": p["lower_sig"],
            "upper_edge": p["upper_edge"],
            "lower_edge": p["lower_edge"],
            "upper_layer": p["upper_layer"],
            "lower_layer": p["lower_layer"],
            "description": (
                "在统一板间平移模型下，这一对没有任何焊盘重合。上下两个连接器都在同一板边"
                "（TOP/TOP 或 BOTTOM/BOTTOM）；把下层板按 -2817.4 mil 平移后，它们反而被拉开。"
                "两侧信号脚都是 0，属于备用连接器；但如果两个都装上，物理上不能同时咬合。"
            ),
        })
    if pw_bad:
        problems.append({
            "id": "P1-POWER-PATTERN",
            "severity": "P1",
            "type": "power-pin-pattern",
            "count": len(pw_bad),
            "description": "Some 60p connectors do not follow 1-4 GND / 5-8 +5V / 9-10 +VLED or have empty pads.",
            "evidence": pw_bad[:12],
        })
    problems.append({
        "id": "P0-MECH-SAME-MALE",
        "severity": "P0",
        "type": "mechanical-compatibility",
        "count": total_connectors,
        "description": (
            "160 个 60p 连接器全部使用同一个封装名 "
            "HDR-SMD_60P-P2.54-V-M-R2-C30-S7.4；各模块是各自导入的副本，"
            "footprint uuid / libraryUuid 不同，但封装名和几何相同。"
            "如果板卡是直接上下对插，两个公头不能咬合；必须有中间母座、雌雄转接件或排线转接。"
            "PCB 焊盘数据本身不能证明这个中间件存在。"
        ),
    })
    problems.append({
        "id": "P1-MECH-SAME-LAYER",
        "severity": "P1",
        "type": "assembly-orientation-unproven",
        "count": len(pass_pairs),
        "description": (
            "71 个完全正确的配对全部是同层对同层：J3/J1 为 L1/L1（38 对），"
            "J4/J2 为 L2/L2（33 对）。本次焊盘重合是纯平移、不翻板模型；"
            "真实面对面叠板如果要求翻一块板，脚序会镜像，同脚号网络对应就不再成立。"
            "在宣布这 71 对物理可装之前，必须用装配图/3D 确认翻板方式。"
        ),
    })
    problems.append({
        "id": "P1-B3-EDGE",
        "severity": "P1",
        "type": "connector-edge-violation",
        "count": len(b3),
        "description": "连接器放在错误的板边。B3 要求 J1/J2 在上边、J3/J4 在下边。",
        "evidence": b3,
    })
    problems.append({
        "id": "P2-SPARE-POPULATION",
        "severity": "P2",
        "type": "all-spare-connector-population",
        "count": len(spares),
        "description": (
            "44/160 个 60p 连接器没有任何信号网，只有电源。把所有连接器都装上既没必要，"
            "还会把 7 对不能咬合的备用对一起装上。只应装有效信号对和必要的机械支撑件。"
        ),
        "evidence": spares,
    })
    problems.append({
        "id": "P2-DATA-FRESHNESS",
        "severity": "P2",
        "type": "snapshot-freshness",
        "description": (
            "焊盘坐标来自 connector_pads_fresh.json 的 2026-12-04 04:58 快照。"
            "如果之后 B05-B10 的任何 PCB 改过，必须重跑 export_fresh_20261204.py pads；"
            "本次审计没有现场读 EDA。"
        ),
    })
    problems.append({
        "id": "P2-B06R-COVERAGE",
        "severity": "P2",
        "type": "coverage-gap",
        "description": (
            "本文件覆盖快照里的 B06A_CONV2 10 块板。B06R-8/9/10 尚未 EDA 落地，"
            "没有 PCB 焊盘数据，B06R 目前无法做焊盘级复核。"
        ),
    })

    payload = {
        "generated_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "source": os.path.relpath(PADS, ROOT),
        "source_mtime": time.strftime("%Y-%m-%d %H:%M:%S", time.localtime(os.path.getmtime(PADS))),
        "scope": "B05-B10 60p connectors, physical pad coincidence + physical-pad net correspondence; logic not tested",
        "model": {"translation_dy_mil": DY, "flip": False, "mirror": False, "pad_tolerance_mil": TOL},
        "summary": {
            "boards": total_boards,
            "connectors_60p": total_connectors,
            "seams": total_seams,
            "pairs": len(pairs),
            "pass": len(pass_pairs),
            "pin_order_swap": len(pin_swaps),
            "no_geometry": len(no_geom),
            "geometry_mate": len(pass_pairs) + len(pin_swaps),
            "active_pairs": len(active_pairs),
            "active_pass": len(active_pairs) - len(active_bad),
            "active_bad": [p["pair"] for p in active_bad],
            "all_spare_connectors": len(spares),
            "b3_edge_violations": len(b3),
            "power_pattern_connectors": pw_total,
            "power_pattern_bad": len(pw_bad),
            "pass_layer_combinations": dict(layer_stats),
        },
        "per_module": per_module,
        "problems": problems,
        "pairs": [
            {k: v for k, v in p.items() if k != "coincident"}
            for p in pairs
        ],
        "b3_violations": b3,
        "all_spare_connectors": spares,
    }
    with open(OUT_JSON, "w", encoding="utf-8", newline="\n") as f:
        json.dump(payload, f, ensure_ascii=False, indent=1)

    with open(OUT_CSV, "w", encoding="utf-8", newline="") as f:
        w = csv.writer(f)
        w.writerow(["module", "seam", "pair", "status", "active", "geometry", "same_pin",
                    "net_same", "sig_mismatch", "power_mismatch", "upper_sig", "lower_sig",
                    "upper_layer", "lower_layer", "upper_edge", "lower_edge", "max_dev"])
        for p in pairs:
            w.writerow([p["module"], p["seam"], p["pair"], p["status"], p["active"],
                        p["geometry"], p["same_pin"], p["net_same"], p["sig_mismatch"],
                        p["power_mismatch"], p["upper_sig"], p["lower_sig"],
                        p["upper_layer"], p["lower_layer"], p["upper_edge"], p["lower_edge"],
                        "" if p["max_dev"] is None else "%.3f" % p["max_dev"]])

    write_md(payload)
    print("wrote", OUT_MD)
    print("wrote", OUT_JSON)
    print("wrote", OUT_CSV)
    print(json.dumps(payload["summary"], ensure_ascii=False, indent=2))


def fmt_pair(p):
    return "%s [%s]" % (p["pair"], p["status"])


def write_md(payload):
    s = payload["summary"]
    lines = []
    lines.append("# B05～B10 60p 连接器物理安装与网络对应复核\n")
    lines.append("生成时间：%s  " % payload["generated_at"])
    lines.append("数据源：`%s`（EDA PCB 焊盘快照，mtime %s）  " % (payload["source"], payload["source_mtime"]))
    lines.append("模型：统一平移 `dy=%s mil`，不翻转、不镜像，焊盘重合容差 `%s mil`。  " % (payload["model"]["translation_dy_mil"], payload["model"]["pad_tolerance_mil"]))
    lines.append("范围：B05～B10 的 60p 连接器；**不验证逻辑功能**。\n")
    lines.append("## 结论\n")
    lines.append(
        "**B05～B10 没有全部通过。** %d 块板、%d 个 60p 连接器、%d 道接缝、%d 个上下配对。"
        "按“物理焊盘重合 + 重合焊盘上的网名对应”判：**%d/%d 对完全正确，%d 对物理可重合但奇偶脚序互换（网络错），%d 对完全不能重合**。"
        % (s["boards"], s["connectors_60p"], s["seams"], s["pairs"],
           s["pass"], s["pairs"], s["pin_order_swap"], s["no_geometry"])
    )
    lines.append("")
    lines.append(
        "- **%d/%d 对物理焊盘可重合**（%d 对正确 + %d 对脚序互换）；其中 **%d/%d 对有实际信号**，"
        "有信号的配对里 **%d/%d 正确，%d 对错误**。"
        % (s["geometry_mate"], s["pairs"], s["pass"], s["pin_order_swap"],
           s["active_pairs"], s["pairs"], s["active_pass"], s["active_pairs"],
           len(s["active_bad"]))
    )
    lines.append(
        "- **电源脚**：%d/%d 个连接器满足 1-4 GND、5-8 +5V、9-10 +VLED，0 个空焊盘；"
        "%d 个连接器电源脚异常。"
        % (s["power_pattern_connectors"] - s["power_pattern_bad"], s["power_pattern_connectors"],
           s["power_pattern_bad"])
    )
    lines.append(
        "- **7 对完全不能重合**，全部是 J4→J2 备用对，两侧信号均为 0；如果把 160 个连接器全部装上，这 7 对会顶住/错位。"
    )
    lines.append(
        "- **最严重的问题不是这 7 对备用件，而是 B06A-1→2 和 B09A-1→2 的 J3→J1 主信号对**："
        "60/60 焊盘在物理上重合，但所有奇偶脚成对互换，50 个信号网全部接错；电源 10 脚仍是 GND/+5V/+VLED，不会电源短路。"
    )
    lines.append("")
    lines.append("> 修正说明：此前“73/80 可装、4800 个同脚号焊盘对 0 脚差”的结论只按**同脚号**比网名。"
                 "B06A-1/B09A-1 的物理焊盘重合了，但 J3 的 n 脚落在 J1 的 n±1 脚上；同脚号网名当然相同，所以漏掉了奇偶互换。"
                 "本文件改为**先按坐标找物理重合焊盘，再比该焊盘上的网名**。\n")

    lines.append("## 按模块统计\n")
    lines.append("| 模块 | 板数 | 接缝 | 配对数 | 完全正确 | 脚序互换 | 不能重合 | 有信号配对 | 有信号且正确 |")
    lines.append("|---|---:|---:|---:|---:|---:|---:|---:|---:|")
    for m in payload["per_module"]:
        lines.append("| %s | %d | %d | %d | %d | %d | %d | %d | %d |" % (
            m["module"], m["boards"], m["seams"], m["pairs"], m["pass"],
            m["pin_swap"], m["no_geometry"], m["active"], m["active_pass"]))
    lines.append("")

    lines.append("## 问题清单\n")
    for p in payload["problems"]:
        lines.append("### %s %s\n" % (p["id"], p["severity"]))
        lines.append("类型：`%s`  " % p["type"])
        if "pair" in p:
            lines.append("配对：**%s**  " % p["pair"])
        if "count" in p:
            lines.append("数量：%d  " % p["count"])
        if "description" in p:
            lines.append(p["description"] + "  ")
        if p.get("evidence"):
            lines.append("\n证据：\n")
            for e in p["evidence"][:12]:
                if isinstance(e, dict):
                    lines.append("- `%s`" % json.dumps(e, ensure_ascii=False))
                elif isinstance(e, (list, tuple)):
                    lines.append("- `%s`" % json.dumps(e, ensure_ascii=False))
                else:
                    lines.append("- `%s`" % e)
        lines.append("")

    lines.append("## B05 组样例（用户点名）\n")
    lines.append("B05A 共 4 块板、12 个 60p 连接器、6 个上下配对。")
    lines.append("")
    lines.append("| 接缝 | 配对 | 焊盘重合 | 同脚号 | 网名一致 | 有信号脚 | 判定 |")
    lines.append("|---|---|---:|---:|---:|---:|---|")
    for p in payload["pairs"]:
        if p["module"] != "B05":
            continue
        lines.append("| %s | %s→%s | %d/60 | %d/60 | %d/60 | %d | %s |" % (
            p["seam"], p["upper_ref"], p["lower_ref"],
            p["geometry"], p["same_pin"], p["net_same"],
            p["upper_sig"], p["status"]))
    lines.append("")
    lines.append(
        "**B05 的结论：如果只装“有信号的有效对”，B05 是 4/4 全对，能按顺序装。** "
        "B05A-1→2 主 J3 50 信号、J4 1 信号；B05A-2→3 主 J3 28 信号；B05A-3→4 主 J3 30 信号，全部 60/60、0 网差。"
        "唯一不合格的是 `B05A-3 J4 ↔ B05A-4 J2`：0/60，但两侧信号都是 0（纯电源/备用），"
        "把这一对留空（DNP）就不影响 B05 的功能连接。**如果把 12 个连接器全部装上，这一对会装不上。**\n"
    )

    lines.append("## 7 对不能重合的备用对\n")
    lines.append("| 配对 | 几何 | 上层信号 | 下层信号 | 上/下边 | 上/下层 | 根因 |")
    lines.append("|---|---:|---:|---:|---|---|---|")
    for p in payload["pairs"]:
        if p["status"] != "NO_GEOMETRY":
            continue
        root = "同边" if p["upper_edge"] == p["lower_edge"] else "异边"
        lines.append("| %s | %d/60 | %d | %d | %s/%s | L%s/L%s | %s |" % (
            p["pair"], p["geometry"], p["upper_sig"], p["lower_sig"],
            p["upper_edge"], p["lower_edge"], p["upper_layer"], p["lower_layer"], root))
    lines.append("")
    lines.append("这 7 对的两侧信号都是 0，属于备用连接器；不是功能网络断点。"
                 "但它们的连接器本体位置错了，不能和主对接缝一起全装。\n")

    lines.append("## B06A-1 / B09A-1 主信号对的脚序互换\n")
    for p in payload["pairs"]:
        if p["status"] != "PIN_ORDER_SWAP":
            continue
        lines.append("### %s\n" % p["pair"])
        lines.append("60/60 焊盘重合，**0/60 同脚号**；%d 个信号网错位；10 个电源脚同名，%d 个电源脚错位。\n" % (
            p["sig_mismatch"], p["power_mismatch"]))
        lines.append("前 12 个物理焊盘对（上板脚号/网名 → 下板脚号/网名）：\n")
        for e in p["bad"][:12]:
            lines.append("- J3-%s `%s` → J1-%s `%s`" % (e[0], e[1], e[2], e[3]))
        lines.append("")
    lines.append("这是**奇偶脚成对互换**，不是整体平移一位。典型致命点：J3-59 `SHIFT_EN` ↔ J1-60 `CLK`，"
                 "J3-60 `CLK` ↔ J1-59 `SHIFT_EN`；时钟和移位使能互换，主总线无法正常工作。\n")

    lines.append("## B3 连接器边位违规\n")
    lines.append("B3 要求 J1/J2 在上边、J3/J4 在下边。实测违规 %d 处：\n" % len(payload["b3_violations"]))
    lines.append("| 板 | 连接器 | 实际边 | 应为 | 层 | 信号脚 |")
    lines.append("|---|---|---|---|---|---:|")
    for v in payload["b3_violations"]:
        lines.append("| %s | %s | %s | %s | L%s | %d |" % (
            v["board"], v["ref"], v["actual_edge"], v["expected_edge"],
            v["actual_layer"], v["signals"]))
    lines.append("")
    lines.append("这 7 处正好对应 7 对不能重合的备用对。\n")

    lines.append("## 机械/装配层面的阻断项\n")
    lines.append(
        "1. **160 个 60p 连接器全部是同一个封装名** `HDR-SMD_60P-P2.54-V-M-R2-C30-S7.4`"
        "（各模块为各自导入的副本，footprint uuid/libraryUuid 不同，几何相同）。"
        "如果板卡是直接上下对插，两个公头不能咬合；必须有中间母座、雌雄转接件或排线转接。"
        "PCB 焊盘数据不能证明这个中间件存在，必须查 BOM/装配图。\n"
        "2. **71 对“通过”的配对全部是同层对同层**：J3/J1 为 L1/L1，J4/J2 为 L2/L2。"
        "本次焊盘重合是“纯平移、不翻板”模型；真实面对面叠板若需要翻一块板，脚序会镜像，"
        "同脚号网络对应就不再成立。必须用装配图/3D 确认翻板方式。\n"
        "3. 层2连接器本体可能超出板框（此前实测过 19.65 mil 量级），本文件只算焊盘，不含本体包络；"
        "装配前要用 3D/外壳复核。\n"
    )

    lines.append("## 数据边界\n")
    lines.append("- 本文件没有操作 EDA；焊盘坐标/网名来自 `connector_pads_fresh.json` 的 2026-12-04 04:58 快照。"
                 "若之后改过 PCB，必须重跑 `export_fresh_20261204.py pads` 再复核。\n")
    lines.append("- B06 当前是 **B06A 10 板**；B06R-8/9/10 尚未 EDA 落地，没有焊盘数据，B06R 不在本文件结论内。\n")
    lines.append("- 逻辑功能未验证；本文件只回答物理焊盘重合与焊盘级网络对应。\n")

    with open(OUT_MD, "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))
        f.write("\n")


if __name__ == "__main__":
    main()
